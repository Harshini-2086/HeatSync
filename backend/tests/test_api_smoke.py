from fastapi.testclient import TestClient
from pathlib import Path

from app.database import get_db
from app.main import app
from app.services.excel_service import validate_excel


def test_sample_bootstrap_and_analysis_api(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            created = client.post("/api/v1/sample/bootstrap")
            assert created.status_code == 200, created.text
            payload = created.json()
            assert payload["tasks_saved"] == 10
            analysis = client.get(f"/api/v1/schedules/{payload['schedule_id']}/analysis")
            assert analysis.status_code == 200, analysis.text
            body = analysis.json()
            assert len(body["tasks"]) == 10
            assert sum(body["totals"].values()) == 10
            assert body["weather_source"] == "Sample"
    finally:
        app.dependency_overrides.clear()


def test_committed_sample_workbooks_are_readable():
    sample_dir = Path(__file__).resolve().parents[1] / "sample_data"
    zones = {
        "Zone A — Open loading yard",
        "Zone B — Covered inspection area",
        "Zone C — Garden/maintenance area",
        "Zone D — Covered equipment area",
    }
    valid = validate_excel((sample_dir / "sample_schedule.xlsx").read_bytes(), "sample_schedule.xlsx", zones).result
    invalid = validate_excel((sample_dir / "invalid_schedule.xlsx").read_bytes(), "invalid_schedule.xlsx", zones).result
    assert valid.is_valid and valid.valid_rows == 10
    assert not invalid.is_valid
    assert any(item.message == "Row 4 is missing Task Name" for item in invalid.errors)
    assert any(item.message == "Zone X does not exist" for item in invalid.errors)
