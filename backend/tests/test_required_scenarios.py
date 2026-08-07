from datetime import datetime, time
from io import BytesIO

import pandas as pd
import pytest

from app.constants import REQUIRED_EXCEL_COLUMNS
from app.models import Schedule, WeatherRecord
from app.services.conflict_service import check_conflicts, check_equipment_conflict
from app.services.excel_service import validate_excel
from app.services.recommendation_service import find_safer_time, generate_recommendation, save_assessment
from app.services.scoring_service import ScoringInput, calculate_concern_score
from app.services.weather_service import fetch_weather, weather_for_time
from conftest import TEST_DAY, add_task, add_weather


def score_input(**overrides) -> ScoringInput:
    values = {
        "temperature_c": 25,
        "humidity_pct": 40,
        "uv_index": 1,
        "intensity": "Light",
        "duration_minutes": 30,
        "shade": "Full",
        "surface": "Covered floor",
        "airflow": "High",
        "water_distance_m": 20,
        "rest_area_distance_m": 25,
        "worker_factor": "Acclimatized",
    }
    values.update(overrides)
    return ScoringInput(**values)


# 1. Light task in shaded area → Low
def test_light_task_in_shaded_area_is_low():
    result = calculate_concern_score(score_input())
    assert result.level == "Low"
    assert 0 <= result.score <= 29


# 2. Heavy task in direct sun → High/Critical
def test_heavy_task_in_direct_sun_is_high_or_critical():
    result = calculate_concern_score(
        score_input(
            temperature_c=40,
            humidity_pct=55,
            uv_index=9,
            intensity="Heavy",
            duration_minutes=90,
            shade="None",
            surface="Concrete",
            airflow="Low",
            water_distance_m=120,
            rest_area_distance_m=150,
            worker_factor="Unknown",
        )
    )
    assert result.level in {"High", "Critical"}


# 3. Earlier cooler slot available → recommend move
def test_earlier_cooler_slot_recommended(db, site_data):
    _, zones, schedule = site_data
    task = add_task(db, schedule, zones["open"], hour=12, intensity="Very Heavy", duration=90)
    weather = add_weather(db, schedule)
    assessment = save_assessment(db, task, weather_for_time(weather, datetime.combine(TEST_DAY, time(12))))
    recommendations = generate_recommendation(db, task, assessment, weather, list(zones.values()))
    assert any(item.type == "earlier_time" and item.recommended_time < item.original_time for item in recommendations)


# 4. Worker team unavailable → reject that time
def test_worker_team_unavailable_rejects_time(db, site_data):
    _, zones, schedule = site_data
    task = add_task(db, schedule, zones["open"], external_id="T1", hour=12, team="Team Alpha")
    add_task(db, schedule, zones["shaded"], external_id="T2", hour=7, team="Team Alpha")
    result = check_conflicts(db, task, datetime.combine(TEST_DAY, time(7)))
    assert not result.available
    assert result.conflicts[0].type == "worker"


# 5. Equipment unavailable → search another time
def test_equipment_conflict_causes_search_for_another_time(db, site_data):
    _, zones, schedule = site_data
    task = add_task(db, schedule, zones["open"], external_id="T1", hour=12, equipment="Forklift", intensity="Very Heavy")
    add_task(db, schedule, zones["shaded"], external_id="T2", hour=6, equipment="Forklift", team="Team Beta")
    weather = add_weather(db, schedule, {6: 25, 7: 27, 12: 43})
    assessment = save_assessment(db, task, weather_for_time(weather, datetime.combine(TEST_DAY, time(12))))
    candidate = find_safer_time(db, task, assessment, weather, earlier=True)
    assert candidate is not None
    assert candidate.recommended_time.hour == 7


# 6. Vehicle unavailable → reject option
def test_vehicle_unavailable_rejects_option(db, site_data):
    _, zones, schedule = site_data
    task = add_task(db, schedule, zones["open"], external_id="T1", hour=12, vehicle="Site Truck")
    add_task(db, schedule, zones["shaded"], external_id="T2", hour=8, vehicle="Site Truck", team="Team Beta")
    result = check_conflicts(db, task, datetime.combine(TEST_DAY, time(8)))
    assert not result.checks["vehicle_available"]
    assert any(item.type == "vehicle" for item in result.conflicts)


# 7. Deadline would be missed → don't move task
def test_deadline_miss_prevents_later_move(db, site_data):
    _, zones, schedule = site_data
    task = add_task(db, schedule, zones["open"], hour=12, duration=60, deadline_hour=13, intensity="Very Heavy")
    weather = add_weather(db, schedule, {12: 43, 14: 30, 17: 27})
    assessment = save_assessment(db, task, weather_for_time(weather, datetime.combine(TEST_DAY, time(12))))
    assert find_safer_time(db, task, assessment, weather, earlier=False) is None
    result = check_conflicts(db, task, datetime.combine(TEST_DAY, time(14)))
    assert not result.checks["deadline_met"]


# 8. Shaded zone available → recommend zone change
def test_shaded_zone_recommended(db, site_data):
    _, zones, schedule = site_data
    task = add_task(db, schedule, zones["open"], hour=12, intensity="Very Heavy", duration=90)
    weather = add_weather(db, schedule, {12: 43})
    assessment = save_assessment(db, task, weather[0])
    recommendations = generate_recommendation(db, task, assessment, weather, list(zones.values()))
    zone_options = [item for item in recommendations if item.type == "safer_zone"]
    assert zone_options
    assert zone_options[0].recommended_zone.shade in {"High", "Full"}


# 9. Task can't be moved → recommend breaks + manual review
def test_fixed_task_gets_breaks_and_manual_review(db, site_data):
    _, zones, schedule = site_data
    task = add_task(db, schedule, zones["open"], hour=12, intensity="Very Heavy", movable=False)
    weather = add_weather(db, schedule, {12: 43})
    assessment = save_assessment(db, task, weather[0])
    recommendations = generate_recommendation(db, task, assessment, weather, list(zones.values()))
    assert {item.type for item in recommendations} == {"additional_breaks", "manual_review"}


def workbook_bytes(rows: list[dict], drop_column: str | None = None) -> bytes:
    frame = pd.DataFrame(rows)
    if drop_column:
        frame = frame.drop(columns=[drop_column])
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False)
    return buffer.getvalue()


def valid_excel_row(task_id: str = "T001") -> dict:
    return {
        "Task_ID": task_id,
        "Task_Name": "Inspect panels",
        "Task_Date": TEST_DAY,
        "Start_Time": "08:00",
        "Duration_Minutes": 45,
        "Work_Zone": "Zone B — Covered inspection area",
        "Task_Intensity": "Light",
        "Number_of_Workers": 2,
        "Worker_Team": "Team Alpha",
        "Equipment_Required": "Thermal Camera",
        "Vehicle_Required": None,
        "Deadline": "14:00",
        "Can_Be_Moved": "Yes",
        "Outdoor_Task": "Yes",
    }


# 10. Missing Excel column → validation error
def test_missing_excel_column_is_validation_error():
    content = workbook_bytes([valid_excel_row()], drop_column="Task_Name")
    result = validate_excel(content, "schedule.xlsx", {"Zone B — Covered inspection area"}).result
    assert not result.is_valid
    assert "Task_Name" in result.missing_columns


# 11. Weather API unavailable → fall back to sample data
@pytest.mark.asyncio
async def test_weather_failure_falls_back_to_sample(db, site_data):
    _, _, schedule = site_data

    class FailedProvider:
        async def hourly(self, latitude, longitude, day):
            raise RuntimeError("offline")

    records, source = await fetch_weather(db, schedule, provider=FailedProvider())
    assert source == "Sample"
    assert len(records) >= 12


# 12. Duplicate Task_ID → upload error
def test_duplicate_task_id_is_upload_error():
    content = workbook_bytes([valid_excel_row("T004"), valid_excel_row("T004")])
    result = validate_excel(content, "schedule.xlsx", {"Zone B — Covered inspection area"}).result
    assert not result.is_valid
    assert any(item.message == "Task ID T004 is repeated" for item in result.errors)
    assert result.invalid_rows == 2


# 13. Two tasks share equipment → conflict detected
def test_shared_equipment_conflict_detected(db, site_data):
    _, zones, schedule = site_data
    first = add_task(db, schedule, zones["open"], external_id="T1", hour=10, equipment="Forklift")
    second = add_task(db, schedule, zones["shaded"], external_id="T2", hour=10, equipment="Forklift", team="Team Beta")
    assert check_equipment_conflict(first, second)
    result = check_conflicts(db, first, datetime.combine(TEST_DAY, time(10)))
    assert any(item.type == "equipment" for item in result.conflicts)


# 14. All safer times occupied → manual review requested
def test_all_safer_times_occupied_requests_manual_review(db, site_data):
    _, zones, schedule = site_data
    task = add_task(db, schedule, zones["open"], external_id="TARGET", hour=12, intensity="Very Heavy", team="Team Alpha")
    weather = add_weather(db, schedule)
    for hour in list(range(6, 12)) + list(range(13, 19)):
        add_task(db, schedule, zones["shaded"], external_id=f"B{hour}", hour=hour, duration=60, intensity="Light", team="Team Alpha")
    # Occupy every alternate zone at the target time as well.
    for index, zone_name in enumerate(("shaded", "partial", "covered")):
        add_task(db, schedule, zones[zone_name], external_id=f"Z{index}", hour=12, duration=60, intensity="Light", team=f"Other {index}")
    assessment = save_assessment(db, task, weather_for_time(weather, datetime.combine(TEST_DAY, time(12))))
    recommendations = generate_recommendation(db, task, assessment, weather, list(zones.values()))
    assert "manual_review" in {item.type for item in recommendations}


# 15. Long task can be split → recommend shorter sessions
def test_long_task_can_be_split(db, site_data):
    _, zones, schedule = site_data
    task = add_task(db, schedule, zones["open"], hour=12, duration=120, intensity="Very Heavy")
    weather = add_weather(db, schedule, {12: 43})
    assessment = save_assessment(db, task, weather[0])
    recommendations = generate_recommendation(db, task, assessment, weather, [zones["open"]])
    split = next(item for item in recommendations if item.type == "split_task")
    assert split.revised_score < split.original_score
    assert "sessions" in split.backend_reason
