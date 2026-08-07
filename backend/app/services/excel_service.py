from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd

from ..constants import INTENSITY_SCORES, REQUIRED_EXCEL_COLUMNS
from ..schemas import ExcelValidationResult, ValidationErrorItem


@dataclass
class ValidatedWorkbook:
    result: ExcelValidationResult
    rows: list[dict[str, Any]]


def _missing(value: Any) -> bool:
    return value is None or (isinstance(value, float) and pd.isna(value)) or str(value).strip() == ""


def _parse_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    parsed = pd.to_datetime(value, errors="raise")
    return parsed.date()


def _parse_time(value: Any) -> time:
    if isinstance(value, datetime):
        return value.time().replace(second=0, microsecond=0)
    if isinstance(value, time):
        return value.replace(second=0, microsecond=0)
    if isinstance(value, (int, float)) and not pd.isna(value) and 0 <= float(value) < 1:
        seconds = round(float(value) * 24 * 60 * 60)
        return time((seconds // 3600) % 24, (seconds % 3600) // 60)
    parsed = pd.to_datetime(str(value).strip(), errors="raise")
    return parsed.time().replace(second=0, microsecond=0)


def _parse_deadline(value: Any, task_date: date) -> datetime:
    if isinstance(value, time):
        return datetime.combine(task_date, value)
    if isinstance(value, (int, float)) and not pd.isna(value) and 0 <= float(value) < 1:
        return datetime.combine(task_date, _parse_time(value))
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    parsed = pd.to_datetime(value, errors="raise")
    result = parsed.to_pydatetime().replace(tzinfo=None)
    # A time-like string may be parsed with today's date; keep the schedule date.
    if isinstance(value, str) and ":" in value and not any(char in value for char in ("-", "/")):
        return datetime.combine(task_date, result.time())
    return result


def _yes_no(value: Any) -> bool:
    normalized = str(value).strip().lower()
    if normalized not in {"yes", "no"}:
        raise ValueError("must be Yes or No")
    return normalized == "yes"


def validate_excel(
    content: bytes,
    filename: str,
    valid_zone_names: set[str],
) -> ValidatedWorkbook:
    extension = Path(filename).suffix.lower()
    if extension not in {".xlsx", ".xlsm"}:
        result = ExcelValidationResult(
            total_rows=0,
            valid_rows=0,
            invalid_rows=0,
            errors=[ValidationErrorItem(field="file", message="File must be an .xlsx or .xlsm workbook")],
            is_valid=False,
        )
        return ValidatedWorkbook(result, [])

    try:
        frame = pd.read_excel(BytesIO(content), engine="openpyxl")
    except Exception as exc:
        result = ExcelValidationResult(
            total_rows=0,
            valid_rows=0,
            invalid_rows=0,
            errors=[ValidationErrorItem(field="file", message=f"Workbook could not be read: {exc}")],
            is_valid=False,
        )
        return ValidatedWorkbook(result, [])

    frame.columns = [str(column).strip() for column in frame.columns]
    missing_columns = [column for column in REQUIRED_EXCEL_COLUMNS if column not in frame.columns]
    if missing_columns:
        errors = [ValidationErrorItem(field=column, message=f"Missing required column: {column}") for column in missing_columns]
        result = ExcelValidationResult(
            total_rows=len(frame),
            valid_rows=0,
            invalid_rows=len(frame),
            missing_columns=missing_columns,
            errors=errors,
            is_valid=False,
        )
        return ValidatedWorkbook(result, [])

    errors: list[ValidationErrorItem] = []
    normalized_rows: list[dict[str, Any]] = []
    invalid_row_numbers: set[int] = set()
    seen_ids: dict[str, int] = {}

    for index, row in frame.iterrows():
        excel_row = int(index) + 2
        row_errors: list[ValidationErrorItem] = []
        task_id = "" if _missing(row["Task_ID"]) else str(row["Task_ID"]).strip()
        if not task_id:
            row_errors.append(ValidationErrorItem(row=excel_row, field="Task_ID", message=f"Row {excel_row} is missing Task ID"))
        elif task_id in seen_ids:
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id, field="Task_ID", message=f"Task ID {task_id} is repeated"))
            invalid_row_numbers.add(seen_ids[task_id])
        else:
            seen_ids[task_id] = excel_row

        task_name = "" if _missing(row["Task_Name"]) else str(row["Task_Name"]).strip()
        if not task_name:
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Task_Name", message=f"Row {excel_row} is missing Task Name"))

        try:
            task_date = _parse_date(row["Task_Date"])
        except Exception:
            task_date = date.today()
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Task_Date", message=f"Row {excel_row} has an invalid Task Date"))

        try:
            start_time = _parse_time(row["Start_Time"])
        except Exception:
            start_time = time(0, 0)
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Start_Time", message=f"Row {excel_row} has an invalid Start Time"))

        try:
            duration = int(row["Duration_Minutes"])
            if duration <= 0:
                raise ValueError
        except Exception:
            duration = 0
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Duration_Minutes", message="Duration must be greater than zero"))

        zone_name = "" if _missing(row["Work_Zone"]) else str(row["Work_Zone"]).strip()
        if zone_name not in valid_zone_names:
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Work_Zone", message=f"{zone_name or 'Work zone'} does not exist"))

        intensity = "" if _missing(row["Task_Intensity"]) else str(row["Task_Intensity"]).strip()
        if intensity not in INTENSITY_SCORES:
            row_errors.append(
                ValidationErrorItem(
                    row=excel_row,
                    task_id=task_id or None,
                    field="Task_Intensity",
                    message="Task Intensity must be Light, Moderate, Heavy, or Very Heavy",
                )
            )

        try:
            worker_count = int(row["Number_of_Workers"])
            if worker_count <= 0:
                raise ValueError
        except Exception:
            worker_count = 0
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Number_of_Workers", message="Number of workers must be greater than zero"))

        worker_team = "" if _missing(row["Worker_Team"]) else str(row["Worker_Team"]).strip()
        if not worker_team:
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Worker_Team", message=f"Row {excel_row} is missing Worker Team"))

        try:
            deadline = _parse_deadline(row["Deadline"], task_date)
        except Exception:
            deadline = datetime.combine(task_date, time(23, 59))
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Deadline", message=f"Row {excel_row} has an invalid Deadline"))

        try:
            can_be_moved = _yes_no(row["Can_Be_Moved"])
        except Exception:
            can_be_moved = False
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Can_Be_Moved", message="Can Be Moved must be Yes or No"))
        try:
            outdoor_task = _yes_no(row["Outdoor_Task"])
        except Exception:
            outdoor_task = True
            row_errors.append(ValidationErrorItem(row=excel_row, task_id=task_id or None, field="Outdoor_Task", message="Outdoor Task must be Yes or No"))

        if row_errors:
            invalid_row_numbers.add(excel_row)
            errors.extend(row_errors)
            continue

        normalized_rows.append(
            {
                "external_id": task_id,
                "name": task_name,
                "task_date": task_date,
                "start_time": start_time,
                "duration_minutes": duration,
                "work_zone_name": zone_name,
                "task_intensity": intensity,
                "number_of_workers": worker_count,
                "worker_team": worker_team,
                "equipment_required": None if _missing(row["Equipment_Required"]) else str(row["Equipment_Required"]).strip(),
                "vehicle_required": None if _missing(row["Vehicle_Required"]) else str(row["Vehicle_Required"]).strip(),
                "deadline": deadline,
                "can_be_moved": can_be_moved,
                "outdoor_task": outdoor_task,
                "worker_factor": "Unknown",
            }
        )

    # The first occurrence of a duplicate is also invalid; do not silently keep it.
    duplicate_ids = {error.task_id for error in errors if error.message.endswith("is repeated")}
    if duplicate_ids:
        normalized_rows = [row for row in normalized_rows if row["external_id"] not in duplicate_ids]

    invalid_rows = len(invalid_row_numbers)
    result = ExcelValidationResult(
        total_rows=len(frame),
        valid_rows=len(frame) - invalid_rows,
        invalid_rows=invalid_rows,
        errors=errors,
        is_valid=not errors,
    )
    return ValidatedWorkbook(result, normalized_rows)

