from __future__ import annotations

from datetime import UTC, date, datetime, time
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Worksite(Base):
    __tablename__ = "worksites"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    city: Mapped[str] = mapped_column(String(120))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    working_start: Mapped[time] = mapped_column(Time, default=time(6, 0))
    working_end: Mapped[time] = mapped_column(Time, default=time(18, 0))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    zones: Mapped[list[WorkZone]] = relationship(back_populates="worksite", cascade="all, delete-orphan")
    schedules: Mapped[list[Schedule]] = relationship(back_populates="worksite", cascade="all, delete-orphan")


class WorkZone(Base):
    __tablename__ = "work_zones"
    __table_args__ = (UniqueConstraint("worksite_id", "name", name="uq_worksite_zone_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    worksite_id: Mapped[int] = mapped_column(ForeignKey("worksites.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(160))
    shade: Mapped[str] = mapped_column(String(32))
    surface: Mapped[str] = mapped_column(String(64))
    airflow: Mapped[str] = mapped_column(String(32))
    water_distance_m: Mapped[int] = mapped_column(Integer)
    rest_area_distance_m: Mapped[int] = mapped_column(Integer)
    capacity: Mapped[int] = mapped_column(Integer, default=1)

    worksite: Mapped[Worksite] = relationship(back_populates="zones")
    tasks: Mapped[list[Task]] = relationship(back_populates="work_zone")


class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    worksite_id: Mapped[int] = mapped_column(ForeignKey("worksites.id", ondelete="CASCADE"))
    schedule_date: Mapped[date] = mapped_column(Date)
    filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32), default="analysed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    worksite: Mapped[Worksite] = relationship(back_populates="schedules")
    tasks: Mapped[list[Task]] = relationship(back_populates="schedule", cascade="all, delete-orphan")
    weather_records: Mapped[list[WeatherRecord]] = relationship(back_populates="schedule", cascade="all, delete-orphan")


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (UniqueConstraint("schedule_id", "external_id", name="uq_schedule_task_external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("schedules.id", ondelete="CASCADE"))
    external_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(255))
    task_date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time] = mapped_column(Time)
    duration_minutes: Mapped[int] = mapped_column(Integer)
    work_zone_id: Mapped[int] = mapped_column(ForeignKey("work_zones.id"))
    task_intensity: Mapped[str] = mapped_column(String(32))
    number_of_workers: Mapped[int] = mapped_column(Integer)
    worker_team: Mapped[str] = mapped_column(String(120))
    equipment_required: Mapped[str | None] = mapped_column(String(255), nullable=True)
    vehicle_required: Mapped[str | None] = mapped_column(String(255), nullable=True)
    deadline: Mapped[datetime] = mapped_column(DateTime)
    can_be_moved: Mapped[bool] = mapped_column(Boolean, default=True)
    outdoor_task: Mapped[bool] = mapped_column(Boolean, default=True)
    worker_factor: Mapped[str] = mapped_column(String(32), default="Unknown")
    prerequisite_task_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    additional_breaks: Mapped[bool] = mapped_column(Boolean, default=False)
    additional_workers: Mapped[bool] = mapped_column(Boolean, default=False)

    schedule: Mapped[Schedule] = relationship(back_populates="tasks")
    work_zone: Mapped[WorkZone] = relationship(back_populates="tasks")
    risk_assessment: Mapped[RiskAssessment | None] = relationship(back_populates="task", cascade="all, delete-orphan", uselist=False)
    recommendations: Mapped[list[Recommendation]] = relationship(back_populates="task", cascade="all, delete-orphan")


class WeatherRecord(Base):
    __tablename__ = "weather_records"
    __table_args__ = (UniqueConstraint("schedule_id", "recorded_at", name="uq_schedule_weather_hour"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("schedules.id", ondelete="CASCADE"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime)
    temperature_c: Mapped[float] = mapped_column(Float)
    humidity_pct: Mapped[float] = mapped_column(Float)
    wind_kph: Mapped[float] = mapped_column(Float)
    uv_index: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(24))

    schedule: Mapped[Schedule] = relationship(back_populates="weather_records")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), unique=True)
    weather_record_id: Mapped[int | None] = mapped_column(ForeignKey("weather_records.id"), nullable=True)
    concern_score: Mapped[int] = mapped_column(Integer)
    concern_level: Mapped[str] = mapped_column(String(24))
    score_breakdown: Mapped[dict[str, Any]] = mapped_column(JSON)
    main_reasons: Mapped[list[str]] = mapped_column(JSON)
    warning: Mapped[str] = mapped_column(Text)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    task: Mapped[Task] = relationship(back_populates="risk_assessment")
    weather_record: Mapped[WeatherRecord | None] = relationship()


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(64))
    original_time: Mapped[datetime] = mapped_column(DateTime)
    recommended_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    original_zone_id: Mapped[int] = mapped_column(ForeignKey("work_zones.id"))
    recommended_zone_id: Mapped[int | None] = mapped_column(ForeignKey("work_zones.id"), nullable=True)
    original_score: Mapped[int] = mapped_column(Integer)
    revised_score: Mapped[int] = mapped_column(Integer)
    recommendation_score: Mapped[float] = mapped_column(Float)
    conflict_status: Mapped[dict[str, Any]] = mapped_column(JSON)
    backend_reason: Mapped[str] = mapped_column(Text)
    verified_payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    gemini_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    supervisor_decision: Mapped[str] = mapped_column(String(24), default="Pending")
    supervisor_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    task: Mapped[Task] = relationship(back_populates="recommendations")
    original_zone: Mapped[WorkZone] = relationship(foreign_keys=[original_zone_id])
    recommended_zone: Mapped[WorkZone | None] = relationship(foreign_keys=[recommended_zone_id])
