from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


ConcernLevel = Literal["Low", "Moderate", "High", "Critical"]
WeatherSource = Literal["Live", "Stored", "Manual", "Sample"]


class WorksiteCreate(BaseModel):
    name: str
    city: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    working_start: time = time(6, 0)
    working_end: time = time(18, 0)


class WorksiteOut(WorksiteCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class ValidationErrorItem(BaseModel):
    row: int | None = None
    task_id: str | None = None
    field: str | None = None
    message: str


class ExcelValidationResult(BaseModel):
    total_rows: int
    valid_rows: int
    invalid_rows: int
    missing_columns: list[str] = []
    errors: list[ValidationErrorItem] = []
    is_valid: bool


class WeatherPoint(BaseModel):
    recorded_at: datetime
    temperature_c: float
    humidity_pct: float
    wind_kph: float
    uv_index: float
    source: WeatherSource


class ManualWeatherRequest(BaseModel):
    schedule_id: int
    points: list[WeatherPoint]


class ScoreRequest(BaseModel):
    temperature_c: float
    humidity_pct: float
    uv_index: float
    intensity: Literal["Light", "Moderate", "Heavy", "Very Heavy"]
    duration_minutes: int = Field(gt=0)
    shade: str
    surface: str
    airflow: str
    water_distance_m: int
    rest_area_distance_m: int
    worker_factor: Literal["Acclimatized", "Unknown", "New/returning", "Reported discomfort"] = "Unknown"
    additional_breaks: bool = False
    additional_workers: bool = False


class ScoreResult(BaseModel):
    score: int
    level: ConcernLevel
    warning: str
    weather_category: str
    breakdown: dict[str, int]
    main_reasons: list[str]


class ConflictRequest(BaseModel):
    task_id: int
    proposed_start: datetime
    proposed_zone_id: int | None = None
    proposed_duration_minutes: int | None = Field(default=None, gt=0)


class ConflictItem(BaseModel):
    type: str
    message: str
    blocking_task_id: int | None = None


class ConflictResult(BaseModel):
    available: bool
    checks: dict[str, bool]
    conflicts: list[ConflictItem]


class RecommendationOut(BaseModel):
    id: int
    task_id: int
    type: str
    original_time: datetime
    recommended_time: datetime | None
    original_zone: str
    recommended_zone: str | None
    original_score: int
    revised_score: int
    recommendation_score: float
    conflict_status: dict[str, Any]
    backend_reason: str
    gemini_explanation: str | None
    supervisor_decision: str


class DecisionRequest(BaseModel):
    decision: Literal["Accepted", "Rejected", "Modified"]
    note: str | None = None
    modified_time: datetime | None = None
    modified_zone_id: int | None = None


class ExplanationRequest(BaseModel):
    explanation_type: Literal["classification", "recommendation", "rejection", "daily_summary", "qa"]
    verified_data: dict[str, Any]
    question: str | None = None


class ExplanationResponse(BaseModel):
    text: str
    source: Literal["Gemini", "Template"]


class UploadResponse(BaseModel):
    schedule_id: int
    validation: ExcelValidationResult
    weather_source: WeatherSource
    tasks_saved: int
    assessments_created: int
    recommendations_created: int


class TaskAnalysisOut(BaseModel):
    id: int
    task_id: str
    name: str
    task_date: date
    start_time: time
    duration_minutes: int
    zone: str
    intensity: str
    worker_team: str
    equipment_required: str | None
    vehicle_required: str | None
    deadline: datetime
    can_be_moved: bool
    score: int
    level: ConcernLevel
    warning: str
    score_breakdown: dict[str, int]
    main_reasons: list[str]
    weather: WeatherPoint
    recommendations: list[RecommendationOut]


class ScheduleAnalysisOut(BaseModel):
    schedule_id: int
    schedule_date: date
    worksite: WorksiteOut
    weather_source: WeatherSource
    weather: list[WeatherPoint]
    totals: dict[str, int]
    highest_concern_task_id: int | None
    tasks: list[TaskAnalysisOut]
    comparison: dict[str, Any]
