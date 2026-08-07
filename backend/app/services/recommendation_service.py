from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..constants import RECOMMENDATION_PENALTIES, RECOMMENDATION_PRIORITY
from ..models import Recommendation, RiskAssessment, Task, WeatherRecord, WorkZone
from ..schemas import ConflictResult, ScoreResult
from .conflict_service import check_conflicts
from .scoring_service import ScoringInput, calculate_concern_score
from .weather_service import weather_for_time


@dataclass
class Candidate:
    type: str
    recommended_time: datetime | None
    recommended_zone: WorkZone | None
    revised: ScoreResult
    conflicts: ConflictResult
    backend_reason: str
    recommendation_score: float


def _start(task: Task) -> datetime:
    return datetime.combine(task.task_date, task.start_time)


def _score_task(
    task: Task,
    zone: WorkZone,
    weather: WeatherRecord,
    *,
    duration_minutes: int | None = None,
    additional_breaks: bool | None = None,
    additional_workers: bool | None = None,
) -> ScoreResult:
    return calculate_concern_score(
        ScoringInput(
            temperature_c=weather.temperature_c,
            humidity_pct=weather.humidity_pct,
            uv_index=weather.uv_index,
            intensity=task.task_intensity,
            duration_minutes=duration_minutes or task.duration_minutes,
            shade=zone.shade,
            surface=zone.surface,
            airflow=zone.airflow,
            water_distance_m=zone.water_distance_m,
            rest_area_distance_m=zone.rest_area_distance_m,
            worker_factor=task.worker_factor,
            additional_breaks=task.additional_breaks if additional_breaks is None else additional_breaks,
            additional_workers=task.additional_workers if additional_workers is None else additional_workers,
        )
    )


def _rank(original_score: int, revised_score: int, recommendation_type: str, original_time: datetime, new_time: datetime | None) -> float:
    penalty = 0.0
    if new_time and new_time > original_time:
        penalty += (new_time - original_time).total_seconds() / 3600 * RECOMMENDATION_PENALTIES["delay_per_hour"]
    if recommendation_type == "safer_zone":
        penalty += RECOMMENDATION_PENALTIES["zone_change"]
    if recommendation_type == "additional_workers":
        penalty += RECOMMENDATION_PENALTIES["additional_workers"]
    if recommendation_type == "split_task":
        penalty += RECOMMENDATION_PENALTIES["split_task"]
    if recommendation_type in {"earlier_time", "later_time", "task_swap", "delay_flexible_task"}:
        penalty += RECOMMENDATION_PENALTIES["schedule_disruption"]
    return round(original_score - revised_score - penalty, 2)


def _best_time_candidate(
    db: Session,
    task: Task,
    assessment: RiskAssessment,
    weather_records: list[WeatherRecord],
    direction: str,
) -> Candidate | None:
    original_time = _start(task)
    if direction == "earlier_time":
        records = sorted((item for item in weather_records if item.recorded_at < original_time), key=lambda item: item.recorded_at, reverse=True)
    else:
        records = sorted((item for item in weather_records if item.recorded_at > original_time), key=lambda item: item.recorded_at)
    valid: list[Candidate] = []
    for record in records:
        conflicts = check_conflicts(db, task, record.recorded_at)
        if not conflicts.available:
            continue
        revised = _score_task(task, task.work_zone, record)
        if revised.score >= assessment.concern_score:
            continue
        reduction = assessment.concern_score - revised.score
        valid.append(
            Candidate(
                type=direction,
                recommended_time=record.recorded_at,
                recommended_zone=task.work_zone,
                revised=revised,
                conflicts=conflicts,
                backend_reason=f"Move to {record.recorded_at:%H:%M}; verified hourly conditions reduce concern by {reduction} points without a resource, zone, dependency, or deadline conflict.",
                recommendation_score=_rank(assessment.concern_score, revised.score, direction, original_time, record.recorded_at),
            )
        )
    return max(valid, key=lambda item: (item.recommendation_score, -abs((item.recommended_time - original_time).total_seconds()))) if valid else None


def find_safer_time(
    db: Session,
    task: Task,
    assessment: RiskAssessment,
    weather_records: list[WeatherRecord],
    earlier: bool = True,
) -> Candidate | None:
    return _best_time_candidate(db, task, assessment, weather_records, "earlier_time" if earlier else "later_time")


def find_safer_zone(
    db: Session,
    task: Task,
    assessment: RiskAssessment,
    weather_records: list[WeatherRecord],
    zones: list[WorkZone],
) -> Candidate | None:
    original_time = _start(task)
    weather = weather_for_time(weather_records, original_time)
    candidates: list[Candidate] = []
    for zone in zones:
        if zone.id == task.work_zone_id:
            continue
        conflicts = check_conflicts(db, task, original_time, proposed_zone_id=zone.id)
        if not conflicts.available:
            continue
        revised = _score_task(task, zone, weather)
        if revised.score >= assessment.concern_score:
            continue
        candidates.append(
            Candidate(
                type="safer_zone",
                recommended_time=original_time,
                recommended_zone=zone,
                revised=revised,
                conflicts=conflicts,
                backend_reason=f"Use {zone.name}; its verified shade, airflow, water and rest-area conditions reduce concern by {assessment.concern_score - revised.score} points.",
                recommendation_score=_rank(assessment.concern_score, revised.score, "safer_zone", original_time, original_time),
            )
        )
    return max(candidates, key=lambda item: item.recommendation_score) if candidates else None


def _task_swap_candidate(
    db: Session,
    task: Task,
    assessment: RiskAssessment,
    weather_records: list[WeatherRecord],
) -> Candidate | None:
    original_time = _start(task)
    original_intensity_score = assessment.score_breakdown["task_intensity"]
    other_tasks = db.scalars(select(Task).where(Task.schedule_id == task.schedule_id, Task.id != task.id, Task.can_be_moved.is_(True))).all()
    candidates: list[Candidate] = []
    for other in other_tasks:
        other_assessment = other.risk_assessment
        if not other_assessment or other_assessment.score_breakdown["task_intensity"] >= original_intensity_score:
            continue
        other_time = _start(other)
        first_check = check_conflicts(db, task, other_time, ignore_task_ids={other.id})
        second_check = check_conflicts(db, other, original_time, ignore_task_ids={task.id})
        if not first_check.available or not second_check.available:
            continue
        weather = weather_for_time(weather_records, other_time)
        revised = _score_task(task, task.work_zone, weather)
        if revised.score >= assessment.concern_score:
            continue
        candidates.append(
            Candidate(
                type="task_swap",
                recommended_time=other_time,
                recommended_zone=task.work_zone,
                revised=revised,
                conflicts=first_check,
                backend_reason=f"Swap times with lighter task {other.external_id}; both revised placements pass the ordered hard-constraint checks.",
                recommendation_score=_rank(assessment.concern_score, revised.score, "task_swap", original_time, other_time),
            )
        )
    return max(candidates, key=lambda item: item.recommendation_score) if candidates else None


def _control_candidates(
    db: Session,
    task: Task,
    assessment: RiskAssessment,
    weather_records: list[WeatherRecord],
) -> list[Candidate]:
    original_time = _start(task)
    weather = weather_for_time(weather_records, original_time)
    controls: list[Candidate] = []

    if task.duration_minutes > 60 and task.can_be_moved:
        split_duration = max(30, ceil(task.duration_minutes / 2))
        conflicts = check_conflicts(db, task, original_time, proposed_duration_minutes=split_duration)
        if conflicts.available:
            revised = _score_task(task, task.work_zone, weather, duration_minutes=split_duration, additional_breaks=True)
            if revised.score < assessment.concern_score:
                controls.append(
                    Candidate(
                        type="split_task",
                        recommended_time=original_time,
                        recommended_zone=task.work_zone,
                        revised=revised,
                        conflicts=conflicts,
                        backend_reason=f"Split the {task.duration_minutes}-minute task into sessions of about {split_duration} minutes with a recovery break between them.",
                        recommendation_score=_rank(assessment.concern_score, revised.score, "split_task", original_time, original_time),
                    )
                )

    base_conflicts = check_conflicts(db, task, original_time)
    if base_conflicts.available and not task.additional_breaks:
        revised = _score_task(task, task.work_zone, weather, additional_breaks=True)
        controls.append(
            Candidate(
                type="additional_breaks",
                recommended_time=original_time,
                recommended_zone=task.work_zone,
                revised=revised,
                conflicts=base_conflicts,
                backend_reason="Add planned recovery breaks; the verified protection allowance reduces concern by 2 points without changing task data.",
                recommendation_score=_rank(assessment.concern_score, revised.score, "additional_breaks", original_time, original_time),
            )
        )
    if base_conflicts.available and not task.additional_workers and task.can_be_moved:
        all_tasks = db.scalars(select(Task).where(Task.schedule_id == task.schedule_id)).all()
        known_teams = {item.worker_team for item in all_tasks if item.worker_team and item.worker_team != task.worker_team}
        busy_teams: set[str] = set()
        task_end = original_time + timedelta(minutes=task.duration_minutes)
        for other in all_tasks:
            if other.id == task.id:
                continue
            other_start = _start(other)
            other_end = other_start + timedelta(minutes=other.duration_minutes)
            if original_time < other_end and other_start < task_end:
                busy_teams.add(other.worker_team)
        available_teams = sorted(known_teams - busy_teams)
        if available_teams:
            revised = _score_task(task, task.work_zone, weather, additional_workers=True)
            controls.append(
                Candidate(
                    type="additional_workers",
                    recommended_time=original_time,
                    recommended_zone=task.work_zone,
                    revised=revised,
                    conflicts=base_conflicts,
                    backend_reason=f"Add verified available workers from {available_teams[0]} to share exposure; the configured protection allowance reduces concern by 1 point.",
                    recommendation_score=_rank(assessment.concern_score, revised.score, "additional_workers", original_time, original_time),
                )
            )
    return controls


def _manual_candidate(task: Task, assessment: RiskAssessment) -> Candidate:
    original_time = _start(task)
    conflicts = ConflictResult(
        available=True,
        checks={
            "worker_available": True,
            "equipment_available": True,
            "vehicle_available": True,
            "zone_available": True,
            "deadline_met": True,
            "movable": task.can_be_moved,
            "dependencies_met": True,
            "within_working_hours": True,
        },
        conflicts=[],
    )
    revised = ScoreResult(
        score=assessment.concern_score,
        level=assessment.concern_level,
        warning=assessment.warning,
        weather_category="Verified assessment",
        breakdown=assessment.score_breakdown,
        main_reasons=assessment.main_reasons,
    )
    return Candidate(
        type="manual_review",
        recommended_time=None,
        recommended_zone=None,
        revised=revised,
        conflicts=conflicts,
        backend_reason="No auto-change is proposed. A supervisor or safety officer must review the verified constraints and choose the next action.",
        recommendation_score=0,
    )


def generate_recommendation(
    db: Session,
    task: Task,
    assessment: RiskAssessment,
    weather_records: list[WeatherRecord],
    zones: list[WorkZone],
) -> list[Recommendation]:
    if assessment.concern_level not in {"High", "Critical"}:
        return []

    db.execute(delete(Recommendation).where(Recommendation.task_id == task.id))
    candidates: list[Candidate] = []
    if task.can_be_moved:
        # Candidate types are evaluated in the required priority order.
        for candidate in (
            find_safer_time(db, task, assessment, weather_records, earlier=True),
            find_safer_time(db, task, assessment, weather_records, earlier=False),
            find_safer_zone(db, task, assessment, weather_records, zones),
            _task_swap_candidate(db, task, assessment, weather_records),
        ):
            if candidate:
                candidates.append(candidate)
        candidates.extend(_control_candidates(db, task, assessment, weather_records))
    else:
        # A fixed task may receive non-scheduling controls, plus explicit manual review.
        candidates.extend(candidate for candidate in _control_candidates(db, task, assessment, weather_records) if candidate.type == "additional_breaks")
        candidates.append(_manual_candidate(task, assessment))

    meaningful = [candidate for candidate in candidates if candidate.revised.score < assessment.concern_score]
    scheduling_types = {"earlier_time", "later_time", "safer_zone", "task_swap", "split_task", "delay_flexible_task"}
    if task.can_be_moved and not any(candidate.type in scheduling_types for candidate in meaningful):
        # Minor controls may help, but they are not a safe scheduling alternative.
        # Keep manual review visible when every time/zone/swap/split option is blocked.
        candidates.append(_manual_candidate(task, assessment))
        meaningful.append(candidates[-1])
    meaningful.sort(key=lambda item: (-item.recommendation_score, RECOMMENDATION_PRIORITY[item.type]))
    selected = meaningful[:2]
    if not selected:
        selected = [_manual_candidate(task, assessment)]
    elif not task.can_be_moved and not any(item.type == "manual_review" for item in selected):
        selected = selected[:1] + [_manual_candidate(task, assessment)]

    original_time = _start(task)
    saved: list[Recommendation] = []
    for candidate in selected[:2]:
        payload = {
            "task_name": task.name,
            "original_time": original_time.isoformat(),
            "recommended_time": candidate.recommended_time.isoformat() if candidate.recommended_time else None,
            "original_zone": task.work_zone.name,
            "recommended_zone": candidate.recommended_zone.name if candidate.recommended_zone else None,
            "original_score": assessment.concern_score,
            "revised_score": candidate.revised.score,
            "original_level": assessment.concern_level,
            "revised_level": candidate.revised.level,
            "main_reasons": assessment.main_reasons,
            "availability_flags": candidate.conflicts.checks,
            "deadline_met": candidate.conflicts.checks.get("deadline_met", True),
        }
        recommendation = Recommendation(
            task_id=task.id,
            type=candidate.type,
            original_time=original_time,
            recommended_time=candidate.recommended_time,
            original_zone_id=task.work_zone_id,
            recommended_zone_id=candidate.recommended_zone.id if candidate.recommended_zone else None,
            original_score=assessment.concern_score,
            revised_score=candidate.revised.score,
            recommendation_score=candidate.recommendation_score,
            conflict_status=candidate.conflicts.model_dump(mode="json"),
            backend_reason=candidate.backend_reason,
            verified_payload=payload,
        )
        db.add(recommendation)
        saved.append(recommendation)
    db.commit()
    for recommendation in saved:
        db.refresh(recommendation)
    return saved


def save_assessment(db: Session, task: Task, weather: WeatherRecord) -> RiskAssessment:
    result = _score_task(task, task.work_zone, weather)
    assessment = task.risk_assessment or RiskAssessment(task_id=task.id)
    assessment.weather_record_id = weather.id
    assessment.concern_score = result.score
    assessment.concern_level = result.level
    assessment.score_breakdown = result.breakdown
    assessment.main_reasons = result.main_reasons
    assessment.warning = result.warning
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return assessment
