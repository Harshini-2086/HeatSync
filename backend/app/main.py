from __future__ import annotations

from datetime import datetime
import re
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from .config import get_settings
from .database import get_db
from .models import Recommendation, RiskAssessment, Schedule, Task, WeatherRecord, WorkZone, Worksite
from .schemas import (
    ConflictRequest,
    ConflictResult,
    DecisionRequest,
    ExcelValidationResult,
    ExplanationRequest,
    ExplanationResponse,
    ManualWeatherRequest,
    RecommendationOut,
    ScheduleAnalysisOut,
    ScoreRequest,
    ScoreResult,
    TaskAnalysisOut,
    UploadResponse,
    WeatherPoint,
    WorksiteCreate,
    WorksiteOut,
)
from .services.conflict_service import check_conflicts
from .services.excel_service import validate_excel
from .services.explanation_service import get_gemini_explanation
from .services.recommendation_service import generate_recommendation, save_assessment
from .services.scoring_service import ScoringInput, calculate_concern_score
from .services.seed_service import ZONE_DEFINITIONS, sample_task_rows, save_tasks, seed_worksite
from .services.weather_service import fetch_weather, weather_for_time


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Deterministic heat-risk decision support. AI explains verified results only.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=settings.cors_origin_list != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
api = settings.api_prefix


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


@app.post(f"{api}/worksites", response_model=WorksiteOut, tags=["worksites"], operation_id="create_worksite")
def create_worksite(payload: WorksiteCreate, db: Session = Depends(get_db)) -> Worksite:
    worksite = Worksite(**payload.model_dump())
    db.add(worksite)
    db.flush()
    for definition in ZONE_DEFINITIONS:
        db.add(WorkZone(worksite_id=worksite.id, capacity=1, **definition))
    db.commit()
    db.refresh(worksite)
    return worksite


@app.get(f"{api}/worksites", response_model=list[WorksiteOut], tags=["worksites"])
def list_worksites(db: Session = Depends(get_db)) -> list[Worksite]:
    return list(db.scalars(select(Worksite).order_by(Worksite.id)).all())


@app.post(f"{api}/sample/bootstrap", response_model=UploadResponse, tags=["sample"], operation_id="bootstrap_sample_data")
async def bootstrap_sample_data(db: Session = Depends(get_db)) -> UploadResponse:
    worksite = seed_worksite(db)
    existing = db.scalar(
        select(Schedule).where(Schedule.worksite_id == worksite.id, Schedule.filename == "sample_schedule.xlsx").order_by(Schedule.id.desc())
    )
    if existing:
        assessment_count = db.scalar(select(func.count(RiskAssessment.id)).join(Task).where(Task.schedule_id == existing.id)) or 0
        recommendation_count = db.scalar(select(func.count(Recommendation.id)).join(Task).where(Task.schedule_id == existing.id)) or 0
        return UploadResponse(
            schedule_id=existing.id,
            validation=ExcelValidationResult(total_rows=10, valid_rows=10, invalid_rows=0, is_valid=True),
            weather_source=existing.weather_records[0].source if existing.weather_records else "Sample",
            tasks_saved=len(existing.tasks),
            assessments_created=assessment_count,
            recommendations_created=recommendation_count,
        )
    rows = sample_task_rows()
    schedule = Schedule(worksite_id=worksite.id, schedule_date=rows[0]["task_date"], filename="sample_schedule.xlsx")
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    tasks = save_tasks(db, schedule, rows)
    weather, source = await fetch_weather(db, schedule, force_sample=True)
    zones = list(db.scalars(select(WorkZone).where(WorkZone.worksite_id == worksite.id)).all())
    recommendation_count = 0
    for task in tasks:
        assessment = save_assessment(db, task, weather_for_time(weather, datetime.combine(task.task_date, task.start_time)))
        recommendations = generate_recommendation(db, task, assessment, weather, zones)
        recommendation_count += len(recommendations)
        for recommendation in recommendations:
            recommendation.gemini_explanation, _ = await get_gemini_explanation("recommendation", recommendation.verified_payload)
    db.commit()
    return UploadResponse(
        schedule_id=schedule.id,
        validation=ExcelValidationResult(total_rows=10, valid_rows=10, invalid_rows=0, is_valid=True),
        weather_source=source,
        tasks_saved=len(tasks),
        assessments_created=len(tasks),
        recommendations_created=recommendation_count,
    )


def _worksite_or_404(db: Session, worksite_id: int) -> Worksite:
    worksite = db.get(Worksite, worksite_id)
    if not worksite:
        raise HTTPException(status_code=404, detail="Worksite not found")
    return worksite


@app.post(f"{api}/schedules/validate", response_model=ExcelValidationResult, tags=["schedules"], operation_id="validate_excel")
async def validate_schedule_excel(
    worksite_id: Annotated[int, Form()],
    file: Annotated[UploadFile, File()],
    db: Session = Depends(get_db),
) -> ExcelValidationResult:
    worksite = _worksite_or_404(db, worksite_id)
    zone_names = {zone.name for zone in worksite.zones}
    validated = validate_excel(await file.read(), file.filename or "schedule.xlsx", zone_names)
    return validated.result


@app.post(f"{api}/schedules/upload", response_model=UploadResponse, tags=["schedules"], operation_id="upload_schedule")
async def upload_schedule(
    worksite_id: Annotated[int, Form()],
    file: Annotated[UploadFile, File()],
    use_sample_weather: Annotated[bool, Form()] = False,
    db: Session = Depends(get_db),
) -> UploadResponse:
    worksite = _worksite_or_404(db, worksite_id)
    content = await file.read()
    validated = validate_excel(content, file.filename or "schedule.xlsx", {zone.name for zone in worksite.zones})
    if not validated.result.is_valid:
        raise HTTPException(status_code=422, detail=validated.result.model_dump(mode="json"))
    dates = {row["task_date"] for row in validated.rows}
    if len(dates) != 1:
        raise HTTPException(status_code=422, detail="A daily schedule must contain exactly one Task_Date")
    schedule = Schedule(worksite_id=worksite.id, schedule_date=dates.pop(), filename=file.filename or "schedule.xlsx")
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    tasks = save_tasks(db, schedule, validated.rows)
    weather, source = await fetch_weather(db, schedule, force_sample=use_sample_weather)
    zones = list(db.scalars(select(WorkZone).where(WorkZone.worksite_id == worksite.id)).all())
    created = 0
    for task in tasks:
        assessment = save_assessment(db, task, weather_for_time(weather, datetime.combine(task.task_date, task.start_time)))
        recommendations = generate_recommendation(db, task, assessment, weather, zones)
        created += len(recommendations)
        for recommendation in recommendations:
            recommendation.gemini_explanation, _ = await get_gemini_explanation("recommendation", recommendation.verified_payload)
    db.commit()
    return UploadResponse(
        schedule_id=schedule.id,
        validation=validated.result,
        weather_source=source,
        tasks_saved=len(tasks),
        assessments_created=len(tasks),
        recommendations_created=created,
    )


@app.post(f"{api}/weather/fetch/{{schedule_id}}", response_model=list[WeatherPoint], tags=["weather"], operation_id="fetch_weather")
async def fetch_schedule_weather(schedule_id: int, db: Session = Depends(get_db)) -> list[WeatherPoint]:
    schedule = db.get(Schedule, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    weather, _ = await fetch_weather(db, schedule)
    return [_weather_out(record) for record in weather]


@app.post(f"{api}/weather/manual", response_model=list[WeatherPoint], tags=["weather"], operation_id="save_manual_weather")
def save_manual_weather(payload: ManualWeatherRequest, db: Session = Depends(get_db)) -> list[WeatherPoint]:
    schedule = db.get(Schedule, payload.schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    db.execute(delete(WeatherRecord).where(WeatherRecord.schedule_id == schedule.id))
    records = [WeatherRecord(schedule_id=schedule.id, **point.model_dump(exclude={"source"}), source="Manual") for point in payload.points]
    db.add_all(records)
    db.commit()
    return [_weather_out(record) for record in records]


@app.post(f"{api}/scores/calculate", response_model=ScoreResult, tags=["analysis"], operation_id="calculate_concern_score")
def calculate_score(payload: ScoreRequest) -> ScoreResult:
    return calculate_concern_score(ScoringInput(**payload.model_dump()))


@app.post(f"{api}/conflicts/check", response_model=ConflictResult, tags=["analysis"], operation_id="check_schedule_conflicts")
def check_schedule_conflicts(payload: ConflictRequest, db: Session = Depends(get_db)) -> ConflictResult:
    task = db.get(Task, payload.task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return check_conflicts(db, task, payload.proposed_start, payload.proposed_zone_id, payload.proposed_duration_minutes)


@app.post(f"{api}/tasks/{{task_id}}/recommendations", response_model=list[RecommendationOut], tags=["recommendations"], operation_id="generate_recommendation")
async def regenerate_task_recommendations(task_id: int, db: Session = Depends(get_db)) -> list[RecommendationOut]:
    task = db.get(Task, task_id)
    if not task or not task.risk_assessment:
        raise HTTPException(status_code=404, detail="Analysed task not found")
    weather = list(db.scalars(select(WeatherRecord).where(WeatherRecord.schedule_id == task.schedule_id)).all())
    zones = list(db.scalars(select(WorkZone).where(WorkZone.worksite_id == task.schedule.worksite_id)).all())
    recommendations = generate_recommendation(db, task, task.risk_assessment, weather, zones)
    for recommendation in recommendations:
        recommendation.gemini_explanation, _ = await get_gemini_explanation("recommendation", recommendation.verified_payload)
    db.commit()
    return [_recommendation_out(item) for item in recommendations]


@app.post(f"{api}/explanations", response_model=ExplanationResponse, tags=["explanations"], operation_id="get_gemini_explanation")
async def explain(payload: ExplanationRequest) -> ExplanationResponse:
    text, source = await get_gemini_explanation(payload.explanation_type, payload.verified_data, payload.question)
    return ExplanationResponse(text=text, source=source)


@app.post(f"{api}/tasks/{{task_id}}/questions", response_model=ExplanationResponse, tags=["explanations"], operation_id="ask_task_question")
async def ask_task_question(task_id: int, question: str, db: Session = Depends(get_db)) -> ExplanationResponse:
    task = db.get(Task, task_id)
    if not task or not task.risk_assessment:
        raise HTTPException(status_code=404, detail="Analysed task not found")
    data = {
        "task_name": task.name,
        "original_time": _task_datetime(task).isoformat(),
        "original_zone": task.work_zone.name,
        "original_score": task.risk_assessment.concern_score,
        "original_level": task.risk_assessment.concern_level,
        "main_reasons": task.risk_assessment.main_reasons,
    }
    explanation_type = "qa"
    time_match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", question, re.IGNORECASE)
    if time_match and any(word in question.casefold() for word in ("reject", "not chosen", "why not", "unavailable")):
        hour = int(time_match.group(1))
        minute = int(time_match.group(2) or 0)
        meridiem = (time_match.group(3) or "").casefold()
        if meridiem == "pm" and hour < 12:
            hour += 12
        if meridiem == "am" and hour == 12:
            hour = 0
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            proposed = datetime.combine(task.task_date, datetime.min.time()).replace(hour=hour, minute=minute)
            conflict_result = check_conflicts(db, task, proposed)
            data["rejected_option"] = proposed.isoformat()
            data["rejection_reasons"] = [item.message for item in conflict_result.conflicts] or ["The option was not rejected by the current hard-constraint checks"]
            data["availability_flags"] = conflict_result.checks
            data["deadline_met"] = conflict_result.checks["deadline_met"]
            explanation_type = "rejection"
    text, source = await get_gemini_explanation(explanation_type, data, question)
    return ExplanationResponse(text=text, source=source)


@app.post(f"{api}/recommendations/{{recommendation_id}}/decision", response_model=RecommendationOut, tags=["recommendations"], operation_id="save_supervisor_decision")
def save_supervisor_decision(recommendation_id: int, payload: DecisionRequest, db: Session = Depends(get_db)) -> RecommendationOut:
    recommendation = db.get(Recommendation, recommendation_id)
    if not recommendation:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    if payload.decision == "Modified":
        if not payload.modified_time and not payload.modified_zone_id:
            raise HTTPException(status_code=422, detail="A modified time or zone is required")
        proposed_time = payload.modified_time or recommendation.original_time
        proposed_zone = payload.modified_zone_id or recommendation.original_zone_id
        result = check_conflicts(db, recommendation.task, proposed_time, proposed_zone)
        if not result.available:
            raise HTTPException(status_code=409, detail=result.model_dump(mode="json"))
        weather = list(db.scalars(select(WeatherRecord).where(WeatherRecord.schedule_id == recommendation.task.schedule_id)).all())
        zone = db.get(WorkZone, proposed_zone)
        from .services.recommendation_service import _score_task

        revised = _score_task(recommendation.task, zone, weather_for_time(weather, proposed_time))
        recommendation.recommended_time = proposed_time
        recommendation.recommended_zone_id = proposed_zone
        recommendation.revised_score = revised.score
        recommendation.conflict_status = result.model_dump(mode="json")
        recommendation.verified_payload = {
            **recommendation.verified_payload,
            "recommended_time": proposed_time.isoformat(),
            "recommended_zone": zone.name,
            "revised_score": revised.score,
            "revised_level": revised.level,
            "availability_flags": result.checks,
            "deadline_met": result.checks["deadline_met"],
        }
    recommendation.supervisor_decision = payload.decision
    recommendation.supervisor_note = payload.note
    db.commit()
    db.refresh(recommendation)
    return _recommendation_out(recommendation)


@app.get(f"{api}/schedules", tags=["schedules"], operation_id="list_previous_analyses")
def list_schedules(db: Session = Depends(get_db)) -> list[dict]:
    schedules = db.scalars(select(Schedule).order_by(Schedule.created_at.desc())).all()
    return [{"id": item.id, "date": item.schedule_date, "filename": item.filename, "status": item.status} for item in schedules]


def _task_datetime(task: Task) -> datetime:
    return datetime.combine(task.task_date, task.start_time)


def _weather_out(record: WeatherRecord) -> WeatherPoint:
    return WeatherPoint(
        recorded_at=record.recorded_at,
        temperature_c=record.temperature_c,
        humidity_pct=record.humidity_pct,
        wind_kph=record.wind_kph,
        uv_index=record.uv_index,
        source=record.source,
    )


def _recommendation_out(item: Recommendation) -> RecommendationOut:
    return RecommendationOut(
        id=item.id,
        task_id=item.task_id,
        type=item.type,
        original_time=item.original_time,
        recommended_time=item.recommended_time,
        original_zone=item.original_zone.name,
        recommended_zone=item.recommended_zone.name if item.recommended_zone else None,
        original_score=item.original_score,
        revised_score=item.revised_score,
        recommendation_score=item.recommendation_score,
        conflict_status=item.conflict_status,
        backend_reason=item.backend_reason,
        gemini_explanation=item.gemini_explanation,
        supervisor_decision=item.supervisor_decision,
    )


@app.get(f"{api}/schedules/{{schedule_id}}/analysis", response_model=ScheduleAnalysisOut, tags=["analysis"], operation_id="get_schedule_analysis")
def get_schedule_analysis(schedule_id: int, db: Session = Depends(get_db)) -> ScheduleAnalysisOut:
    schedule = db.scalar(
        select(Schedule)
        .where(Schedule.id == schedule_id)
        .options(
            selectinload(Schedule.worksite),
            selectinload(Schedule.weather_records),
            selectinload(Schedule.tasks).selectinload(Task.work_zone),
            selectinload(Schedule.tasks).selectinload(Task.risk_assessment).selectinload(RiskAssessment.weather_record),
            selectinload(Schedule.tasks).selectinload(Task.recommendations).selectinload(Recommendation.original_zone),
            selectinload(Schedule.tasks).selectinload(Task.recommendations).selectinload(Recommendation.recommended_zone),
        )
    )
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    totals = {level: 0 for level in ("Low", "Moderate", "High", "Critical")}
    task_outputs: list[TaskAnalysisOut] = []
    highest: Task | None = None
    for task in sorted(schedule.tasks, key=lambda item: item.start_time):
        assessment = task.risk_assessment
        if not assessment or not assessment.weather_record:
            continue
        totals[assessment.concern_level] += 1
        if highest is None or assessment.concern_score > highest.risk_assessment.concern_score:
            highest = task
        task_outputs.append(
            TaskAnalysisOut(
                id=task.id,
                task_id=task.external_id,
                name=task.name,
                task_date=task.task_date,
                start_time=task.start_time,
                duration_minutes=task.duration_minutes,
                zone=task.work_zone.name,
                intensity=task.task_intensity,
                worker_team=task.worker_team,
                equipment_required=task.equipment_required,
                vehicle_required=task.vehicle_required,
                deadline=task.deadline,
                can_be_moved=task.can_be_moved,
                score=assessment.concern_score,
                level=assessment.concern_level,
                warning=assessment.warning,
                score_breakdown=assessment.score_breakdown,
                main_reasons=assessment.main_reasons,
                weather=_weather_out(assessment.weather_record),
                recommendations=[_recommendation_out(item) for item in task.recommendations],
            )
        )
    accepted = [item for task in schedule.tasks for item in task.recommendations if item.supervisor_decision in {"Accepted", "Modified"}]
    critical_after = totals["Critical"]
    for item in accepted:
        if item.verified_payload.get("original_level") == "Critical" and item.verified_payload.get("revised_level") != "Critical":
            critical_after -= 1
    comparison = {
        "critical_before": totals["Critical"],
        "critical_after": max(0, critical_after),
        "conflicts_resolved": sum(1 for item in accepted if item.conflict_status.get("available")),
        "accepted_changes": len(accepted),
        "changes": [
            {
                "task_id": item.task.external_id,
                "task_name": item.task.name,
                "original_time": item.original_time,
                "revised_time": item.recommended_time,
                "original_zone": item.original_zone.name,
                "revised_zone": item.recommended_zone.name if item.recommended_zone else item.original_zone.name,
                "original_score": item.original_score,
                "revised_score": item.revised_score,
            }
            for item in accepted
        ],
    }
    return ScheduleAnalysisOut(
        schedule_id=schedule.id,
        schedule_date=schedule.schedule_date,
        worksite=WorksiteOut.model_validate(schedule.worksite),
        weather_source=schedule.weather_records[0].source if schedule.weather_records else "Manual",
        weather=[_weather_out(item) for item in sorted(schedule.weather_records, key=lambda record: record.recorded_at)],
        totals=totals,
        highest_concern_task_id=highest.id if highest else None,
        tasks=task_outputs,
        comparison=comparison,
    )
