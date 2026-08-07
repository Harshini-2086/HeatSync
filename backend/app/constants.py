from typing import Final


REQUIRED_EXCEL_COLUMNS: Final[tuple[str, ...]] = (
    "Task_ID",
    "Task_Name",
    "Task_Date",
    "Start_Time",
    "Duration_Minutes",
    "Work_Zone",
    "Task_Intensity",
    "Number_of_Workers",
    "Worker_Team",
    "Equipment_Required",
    "Vehicle_Required",
    "Deadline",
    "Can_Be_Moved",
    "Outdoor_Task",
)

INTENSITY_SCORES: Final = {"Light": 5, "Moderate": 12, "Heavy": 20, "Very Heavy": 25}
WORKER_FACTOR_SCORES: Final = {
    "Acclimatized": 2,
    "Unknown": 5,
    "New/returning": 8,
    "Reported discomfort": 10,
}
WEATHER_SCORES: Final = {"Cooler": 5, "Warm": 10, "Hot": 18, "Very hot": 24, "Extreme": 30}

# The brief defines category weights, but not temperature boundaries. These tunable
# apparent-heat boundaries combine temperature, humidity and UV deterministically.
WEATHER_CATEGORY_THRESHOLDS: Final[tuple[tuple[float, str], ...]] = (
    (27.0, "Cooler"),
    (33.0, "Warm"),
    (39.0, "Hot"),
    (45.0, "Very hot"),
    (float("inf"), "Extreme"),
)

DURATION_SCORE_BANDS: Final[tuple[tuple[int, int], ...]] = ((30, 3), (60, 7), (90, 11))
CONCERN_THRESHOLDS: Final[tuple[tuple[int, str], ...]] = (
    (29, "Low"),
    (49, "Moderate"),
    (69, "High"),
    (100, "Critical"),
)
CONCERN_WARNINGS: Final = {
    "Low": "Conditions appear manageable based on the available information.",
    "Moderate": "Review hydration, shade, and break arrangements before starting the task.",
    "High": "Consider changing the task time, location, or duration.",
    "Critical": (
        "This task requires immediate supervisor review. Check whether it can be moved "
        "to a cooler time or safer location."
    ),
}

PROTECTION_POINTS: Final = {
    "water_nearby": 2,
    "rest_area_nearby": 2,
    "strong_shade_or_cooling": 3,
    "additional_breaks": 2,
    "additional_workers": 1,
}
NEARBY_WATER_METRES: Final = 50
NEARBY_REST_METRES: Final = 60

RECOMMENDATION_PRIORITY: Final = {
    "earlier_time": 1,
    "later_time": 2,
    "safer_zone": 3,
    "task_swap": 4,
    "split_task": 5,
    "additional_breaks": 6,
    "additional_workers": 7,
    "delay_flexible_task": 8,
    "manual_review": 9,
}
RECOMMENDATION_PENALTIES: Final = {
    "conflict": 100,
    "delay_per_hour": 1.0,
    "zone_change": 3,
    "team_change": 5,
    "additional_workers": 2,
    "split_task": 4,
    "schedule_disruption": 2,
}

WORKDAY_START_HOUR: Final = 6
WORKDAY_END_HOUR: Final = 18

SAMPLE_WEATHER: Final[list[dict]] = [
    {"hour": 6, "temperature_c": 27.0, "humidity_pct": 74.0, "wind_kph": 8.0, "uv_index": 0.2},
    {"hour": 7, "temperature_c": 29.0, "humidity_pct": 70.0, "wind_kph": 9.0, "uv_index": 1.0},
    {"hour": 8, "temperature_c": 32.0, "humidity_pct": 64.0, "wind_kph": 10.0, "uv_index": 3.0},
    {"hour": 9, "temperature_c": 35.0, "humidity_pct": 58.0, "wind_kph": 11.0, "uv_index": 5.5},
    {"hour": 10, "temperature_c": 38.0, "humidity_pct": 52.0, "wind_kph": 12.0, "uv_index": 7.5},
    {"hour": 11, "temperature_c": 40.0, "humidity_pct": 47.0, "wind_kph": 13.0, "uv_index": 9.0},
    {"hour": 12, "temperature_c": 42.0, "humidity_pct": 43.0, "wind_kph": 14.0, "uv_index": 10.0},
    {"hour": 13, "temperature_c": 43.0, "humidity_pct": 41.0, "wind_kph": 15.0, "uv_index": 10.5},
    {"hour": 14, "temperature_c": 43.0, "humidity_pct": 40.0, "wind_kph": 16.0, "uv_index": 9.5},
    {"hour": 15, "temperature_c": 42.0, "humidity_pct": 41.0, "wind_kph": 17.0, "uv_index": 7.5},
    {"hour": 16, "temperature_c": 40.0, "humidity_pct": 44.0, "wind_kph": 16.0, "uv_index": 5.0},
    {"hour": 17, "temperature_c": 37.0, "humidity_pct": 49.0, "wind_kph": 14.0, "uv_index": 2.5},
    {"hour": 18, "temperature_c": 34.0, "humidity_pct": 54.0, "wind_kph": 12.0, "uv_index": 0.8},
]

