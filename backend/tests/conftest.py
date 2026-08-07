import os
from datetime import date, datetime, time

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Schedule, Task, WeatherRecord, WorkZone, Worksite


TEST_DAY = date(2026, 8, 8)


@pytest.fixture
def db() -> Session:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def site_data(db: Session):
    site = Worksite(name="Test Site", city="Dubai", latitude=25.2, longitude=55.3, working_start=time(6), working_end=time(18))
    db.add(site)
    db.flush()
    zones = {
        "open": WorkZone(worksite_id=site.id, name="Zone A — Open loading yard", shade="None", surface="Concrete", airflow="Low", water_distance_m=120, rest_area_distance_m=150, capacity=1),
        "shaded": WorkZone(worksite_id=site.id, name="Zone B — Covered inspection area", shade="High", surface="Concrete", airflow="Medium", water_distance_m=30, rest_area_distance_m=40, capacity=1),
        "partial": WorkZone(worksite_id=site.id, name="Zone C — Garden/maintenance area", shade="Partial", surface="Soil/grass", airflow="High", water_distance_m=50, rest_area_distance_m=60, capacity=1),
        "covered": WorkZone(worksite_id=site.id, name="Zone D — Covered equipment area", shade="Full", surface="Covered floor", airflow="Medium", water_distance_m=20, rest_area_distance_m=25, capacity=1),
    }
    db.add_all(zones.values())
    schedule = Schedule(worksite_id=site.id, schedule_date=TEST_DAY, filename="test.xlsx")
    db.add(schedule)
    db.commit()
    return site, zones, schedule


def add_task(
    db: Session,
    schedule: Schedule,
    zone: WorkZone,
    *,
    external_id: str = "T001",
    name: str = "Outdoor task",
    hour: int = 12,
    minute: int = 0,
    duration: int = 60,
    intensity: str = "Heavy",
    team: str = "Team Alpha",
    equipment: str | None = None,
    vehicle: str | None = None,
    deadline_hour: int = 18,
    movable: bool = True,
) -> Task:
    task = Task(
        schedule_id=schedule.id,
        external_id=external_id,
        name=name,
        task_date=TEST_DAY,
        start_time=time(hour, minute),
        duration_minutes=duration,
        work_zone_id=zone.id,
        task_intensity=intensity,
        number_of_workers=3,
        worker_team=team,
        equipment_required=equipment,
        vehicle_required=vehicle,
        deadline=datetime.combine(TEST_DAY, time(deadline_hour)),
        can_be_moved=movable,
        outdoor_task=True,
        worker_factor="Unknown",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def add_weather(db: Session, schedule: Schedule, temperatures: dict[int, float] | None = None) -> list[WeatherRecord]:
    temperatures = temperatures or {hour: (27.0 if hour < 9 else 43.0 if 11 <= hour <= 15 else 34.0) for hour in range(6, 19)}
    records = [
        WeatherRecord(
            schedule_id=schedule.id,
            recorded_at=datetime.combine(TEST_DAY, time(hour)),
            temperature_c=temperature,
            humidity_pct=55,
            wind_kph=10,
            uv_index=1 if hour < 9 else 9 if 11 <= hour <= 15 else 3,
            source="Sample",
        )
        for hour, temperature in temperatures.items()
    ]
    db.add_all(records)
    db.commit()
    return records

