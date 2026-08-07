from __future__ import annotations

from dataclasses import dataclass

from ..constants import (
    CONCERN_THRESHOLDS,
    CONCERN_WARNINGS,
    DURATION_SCORE_BANDS,
    INTENSITY_SCORES,
    NEARBY_REST_METRES,
    NEARBY_WATER_METRES,
    PROTECTION_POINTS,
    WEATHER_CATEGORY_THRESHOLDS,
    WEATHER_SCORES,
    WORKER_FACTOR_SCORES,
)
from ..schemas import ScoreResult


@dataclass(frozen=True)
class ScoringInput:
    temperature_c: float
    humidity_pct: float
    uv_index: float
    intensity: str
    duration_minutes: int
    shade: str
    surface: str
    airflow: str
    water_distance_m: int
    rest_area_distance_m: int
    worker_factor: str = "Unknown"
    additional_breaks: bool = False
    additional_workers: bool = False


def weather_category(temperature_c: float, humidity_pct: float, uv_index: float) -> str:
    apparent_heat = temperature_c + max(0.0, humidity_pct - 40.0) * 0.05 + max(0.0, uv_index) * 0.25
    for upper_bound, category in WEATHER_CATEGORY_THRESHOLDS:
        if apparent_heat <= upper_bound:
            return category
    return "Extreme"


def zone_score(shade: str, surface: str, airflow: str) -> int:
    shade_value = shade.strip().lower()
    surface_value = surface.strip().lower()
    airflow_value = airflow.strip().lower()
    if shade_value in {"full", "fully covered"} and airflow_value in {"medium", "high"}:
        return 3
    if shade_value in {"high", "shaded", "full", "fully covered"}:
        return 6
    if shade_value == "partial":
        return 10
    if shade_value in {"none", "open"} and "concrete" in surface_value:
        return 20
    return 15


def duration_score(minutes: int) -> int:
    for upper_bound, score in DURATION_SCORE_BANDS:
        if minutes <= upper_bound:
            return score
    return 15


def classify_task(score: int) -> str:
    bounded = max(0, min(100, score))
    for upper_bound, level in CONCERN_THRESHOLDS:
        if bounded <= upper_bound:
            return level
    return "Critical"


def calculate_concern_score(data: ScoringInput) -> ScoreResult:
    category = weather_category(data.temperature_c, data.humidity_pct, data.uv_index)
    weather = WEATHER_SCORES[category]
    intensity = INTENSITY_SCORES[data.intensity]
    zone = zone_score(data.shade, data.surface, data.airflow)
    duration = duration_score(data.duration_minutes)
    worker = WORKER_FACTOR_SCORES[data.worker_factor]

    protection_items = {
        "water_nearby": data.water_distance_m <= NEARBY_WATER_METRES,
        "rest_area_nearby": data.rest_area_distance_m <= NEARBY_REST_METRES,
        "strong_shade_or_cooling": data.shade.strip().lower() in {"high", "full", "fully covered"},
        "additional_breaks": data.additional_breaks,
        "additional_workers": data.additional_workers,
    }
    protection = min(10, sum(PROTECTION_POINTS[key] for key, active in protection_items.items() if active))
    score = max(0, min(100, weather + intensity + zone + duration + worker - protection))
    level = classify_task(score)

    reasons: list[tuple[int, str]] = [
        (weather, f"{category} hourly weather contributes {weather} points"),
        (intensity, f"{data.intensity} task intensity contributes {intensity} points"),
        (zone, f"The work-zone conditions contribute {zone} points"),
        (duration, f"A {data.duration_minutes}-minute duration contributes {duration} points"),
        (worker, f"Worker status '{data.worker_factor}' contributes {worker} points"),
    ]
    reasons.sort(key=lambda item: item[0], reverse=True)
    main_reasons = [text for _, text in reasons[:3]]
    if protection:
        main_reasons.append(f"Verified protections reduce the score by {protection} points")

    return ScoreResult(
        score=score,
        level=level,
        warning=CONCERN_WARNINGS[level],
        weather_category=category,
        breakdown={
            "weather": weather,
            "task_intensity": intensity,
            "work_zone": zone,
            "duration": duration,
            "worker_factor": worker,
            "protection": -protection,
        },
        main_reasons=main_reasons,
    )

