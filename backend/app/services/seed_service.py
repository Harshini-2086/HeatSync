from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Schedule, Task, WorkZone, Worksite


ZONE_DEFINITIONS = [
    {"name": "Zone A — Open loading yard", "shade": "None", "surface": "Concrete", "airflow": "Low", "water_distance_m": 120, "rest_area_distance_m": 150},
    {"name": "Zone B — Covered inspection area", "shade": "High", "surface": "Concrete", "airflow": "Medium", "water_distance_m": 30, "rest_area_distance_m": 40},
    {"name": "Zone C — Garden/maintenance area", "shade": "Partial", "surface": "Soil/grass", "airflow": "High", "water_distance_m": 50, "rest_area_distance_m": 60},
    {"name": "Zone D — Covered equipment area", "shade": "Full", "surface": "Covered floor", "airflow": "Medium", "water_distance_m": 20, "rest_area_distance_m": 25},
]


def seed_worksite(db: Session) -> Worksite:
    existing = db.scalar(select(Worksite).limit(1))
    if existing:
        return existing
    worksite = Worksite(
        name="HeatSync Demo Worksite",
        city="Dubai",
        latitude=25.2048,
        longitude=55.2708,
        working_start=time(6, 0),
        working_end=time(18, 0),
    )
    db.add(worksite)
    db.flush()
    for definition in ZONE_DEFINITIONS:
        db.add(WorkZone(worksite_id=worksite.id, capacity=1, **definition))
    db.commit()
    db.refresh(worksite)
    return worksite


def save_tasks(db: Session, schedule: Schedule, rows: list[dict]) -> list[Task]:
    zones = {zone.name: zone for zone in db.scalars(select(WorkZone).where(WorkZone.worksite_id == schedule.worksite_id)).all()}
    tasks: list[Task] = []
    for row in rows:
        values = dict(row)
        zone_name = values.pop("work_zone_name")
        task = Task(schedule_id=schedule.id, work_zone_id=zones[zone_name].id, **values)
        db.add(task)
        tasks.append(task)
    db.commit()
    for task in tasks:
        db.refresh(task)
    return tasks


def sample_task_rows(day: date | None = None) -> list[dict]:
    day = day or date.today() + timedelta(days=1)

    def row(
        external_id: str,
        name: str,
        start_hour: int,
        start_minute: int,
        duration: int,
        zone: str,
        intensity: str,
        workers: int,
        team: str,
        equipment: str | None,
        vehicle: str | None,
        deadline_hour: int,
        movable: bool = True,
        prerequisite: str | None = None,
    ) -> dict:
        return {
            "external_id": external_id,
            "name": name,
            "task_date": day,
            "start_time": time(start_hour, start_minute),
            "duration_minutes": duration,
            "work_zone_name": zone,
            "task_intensity": intensity,
            "number_of_workers": workers,
            "worker_team": team,
            "equipment_required": equipment,
            "vehicle_required": vehicle,
            "deadline": datetime.combine(day, time(deadline_hour, 0)),
            "can_be_moved": movable,
            "outdoor_task": True,
            "worker_factor": "Unknown",
            "prerequisite_task_id": prerequisite,
        }

    a, b, c, d = (definition["name"] for definition in ZONE_DEFINITIONS)
    return [
        row("T001", "Unload delivery pallets", 12, 0, 90, a, "Very Heavy", 4, "Team Alpha", "Forklift", "Site Truck", 17),
        row("T002", "Garden irrigation checks", 6, 0, 45, c, "Light", 2, "Team Beta", None, None, 12),
        row("T003", "Inspect electrical panels", 8, 0, 45, b, "Light", 2, "Team Alpha", "Thermal Camera", None, 14),
        row("T004", "Repair loading-yard surface", 13, 30, 120, a, "Heavy", 3, "Team Beta", "Concrete Mixer", None, 18),
        row("T005", "Covered equipment inventory", 9, 0, 60, d, "Moderate", 2, "Team Alpha", None, None, 15),
        row("T006", "Move stored materials", 10, 30, 60, d, "Heavy", 4, "Team Beta", "Forklift", "Site Truck", 16),
        row("T007", "Prune perimeter planting", 15, 45, 75, c, "Moderate", 2, "Team Alpha", "Grounds Kit", None, 18),
        row("T008", "Fixed delivery inspection", 14, 0, 60, a, "Heavy", 2, "Team Alpha", "Thermal Camera", "Site Truck", 15, movable=False),
        row("T009", "Clean covered bay", 16, 0, 45, b, "Moderate", 2, "Team Beta", "Grounds Kit", None, 18),
        row("T010", "Final pallet count", 17, 0, 30, d, "Light", 2, "Team Alpha", None, None, 18, prerequisite="T001"),
    ]

