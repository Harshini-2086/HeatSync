from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Task, WorkZone
from ..schemas import ConflictItem, ConflictResult


def _task_start(task: Task) -> datetime:
    return datetime.combine(task.task_date, task.start_time)


def _overlaps(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    return start_a < end_b and start_b < end_a


def _resources(value: str | None) -> set[str]:
    if not value:
        return set()
    return {item.strip().casefold() for item in value.split(",") if item.strip() and item.strip().casefold() not in {"none", "n/a"}}


def check_worker_conflict(task: Task, other: Task) -> bool:
    return bool(task.worker_team.strip()) and task.worker_team.strip().casefold() == other.worker_team.strip().casefold()


def check_equipment_conflict(task: Task, other: Task) -> bool:
    return bool(_resources(task.equipment_required) & _resources(other.equipment_required))


def check_vehicle_conflict(task: Task, other: Task) -> bool:
    return bool(_resources(task.vehicle_required) & _resources(other.vehicle_required))


def check_deadline(task: Task, proposed_start: datetime, duration_minutes: int | None = None) -> bool:
    duration = duration_minutes or task.duration_minutes
    return proposed_start + timedelta(minutes=duration) <= task.deadline


def check_conflicts(
    db: Session,
    task: Task,
    proposed_start: datetime,
    proposed_zone_id: int | None = None,
    proposed_duration_minutes: int | None = None,
    ignore_task_ids: set[int] | None = None,
) -> ConflictResult:
    zone_id = proposed_zone_id or task.work_zone_id
    duration = proposed_duration_minutes or task.duration_minutes
    proposed_end = proposed_start + timedelta(minutes=duration)
    original_start = _task_start(task)
    ignored = {task.id, *(ignore_task_ids or set())}
    candidates = db.scalars(select(Task).where(Task.schedule_id == task.schedule_id)).all()
    overlapping: list[Task] = []
    for other in candidates:
        if other.id in ignored:
            continue
        other_start = _task_start(other)
        other_end = other_start + timedelta(minutes=other.duration_minutes)
        if _overlaps(proposed_start, proposed_end, other_start, other_end):
            overlapping.append(other)

    conflicts: list[ConflictItem] = []
    checks = {
        "worker_available": True,
        "equipment_available": True,
        "vehicle_available": True,
        "zone_available": True,
        "deadline_met": True,
        "movable": True,
        "dependencies_met": True,
        "within_working_hours": True,
    }

    # Required order is preserved here and in the returned conflict list.
    for other in overlapping:
        if check_worker_conflict(task, other):
            checks["worker_available"] = False
            conflicts.append(ConflictItem(type="worker", message=f"{task.worker_team} overlaps task {other.external_id}", blocking_task_id=other.id))
    for other in overlapping:
        if check_equipment_conflict(task, other):
            checks["equipment_available"] = False
            conflicts.append(ConflictItem(type="equipment", message=f"Required equipment overlaps task {other.external_id}", blocking_task_id=other.id))
    for other in overlapping:
        if check_vehicle_conflict(task, other):
            checks["vehicle_available"] = False
            conflicts.append(ConflictItem(type="vehicle", message=f"Required vehicle overlaps task {other.external_id}", blocking_task_id=other.id))

    zone = db.get(WorkZone, zone_id)
    zone_overlaps = [other for other in overlapping if other.work_zone_id == zone_id]
    capacity = zone.capacity if zone else 1
    if len(zone_overlaps) >= capacity:
        checks["zone_available"] = False
        conflicts.append(ConflictItem(type="work_zone", message=f"{zone.name if zone else 'Work zone'} is already at capacity", blocking_task_id=zone_overlaps[0].id))

    if not check_deadline(task, proposed_start, duration):
        checks["deadline_met"] = False
        conflicts.append(ConflictItem(type="deadline", message="The revised task would finish after its deadline"))

    changed = proposed_start != original_start or zone_id != task.work_zone_id or duration != task.duration_minutes
    if changed and not task.can_be_moved:
        checks["movable"] = False
        conflicts.append(ConflictItem(type="fixed_time", message="This task is marked Can_Be_Moved = No"))

    if task.prerequisite_task_id:
        prerequisite = db.scalar(
            select(Task).where(
                Task.schedule_id == task.schedule_id,
                Task.external_id == task.prerequisite_task_id,
            )
        )
        if prerequisite:
            prerequisite_end = _task_start(prerequisite) + timedelta(minutes=prerequisite.duration_minutes)
            if proposed_start < prerequisite_end:
                checks["dependencies_met"] = False
                conflicts.append(ConflictItem(type="task_dependency", message=f"Task {prerequisite.external_id} must finish first", blocking_task_id=prerequisite.id))

    worksite = task.schedule.worksite
    working_start = datetime.combine(task.task_date, worksite.working_start)
    working_end = datetime.combine(task.task_date, worksite.working_end)
    if proposed_start < working_start or proposed_end > working_end:
        checks["within_working_hours"] = False
        conflicts.append(ConflictItem(type="working_hours", message="The revised task falls outside configured worksite hours"))

    return ConflictResult(available=all(checks.values()), checks=checks, conflicts=conflicts)
