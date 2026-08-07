# HeatSync AI backend

FastAPI is the authoritative calculation and scheduling layer. Concern scores, levels, conflicts, and recommendations are deterministic Python results. Gemini receives a restricted, verified JSON payload only after those results exist and can never change them.

## Prerequisites

- Python 3.11+
- Docker Desktop or another Docker Compose installation
- A Google AI Studio Gemini API key for Gemini-written explanations. Without it, the required template fallback is used automatically.

## Local setup

From the project root:

```powershell
Set-Location .\backend
Copy-Item .env.example .env
docker compose up -d
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\seed.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Using the venv's Python directly avoids both PowerShell execution-policy issues and missing `alembic`/`uvicorn` PATH entries. On macOS/Linux, replace the executable path with `.venv/bin/python`. OpenAPI is at `http://localhost:8000/docs`; health is at `http://localhost:8000/health`.

You can seed through REST instead of the script:

```text
POST http://localhost:8000/api/v1/sample/bootstrap
```

The seed operation is idempotent for `sample_schedule.xlsx`.

## Configuration

Copy `.env.example` and set:

- `DATABASE_URL`: SQLAlchemy PostgreSQL URL.
- `GOOGLE_API_KEY`: Gemini API key from Google AI Studio; blank deliberately exercises the template fallback.
- `GEMINI_MODEL`: defaults to `gemini-3.5-flash`.
- `GEMINI_TIMEOUT_SECONDS`: explanation request timeout before fallback.
- `WEATHER_PROVIDER`: `open-meteo` by default; provider code is isolated in `weather_service.py`.
- `WEATHER_API_KEY`: optional and unused by Open-Meteo.
- `CORS_ORIGINS`: comma-separated deployed client origins, or `*` for local prototyping.

For deployed use, terminate TLS at a reverse proxy/load balancer and set the mobile `EXPO_PUBLIC_API_URL` to an `https://` endpoint. Uvicorn can also serve TLS directly using `--ssl-keyfile` and `--ssl-certfile`. The emulator-only setup uses HTTP on the local development machine.

## Excel format and validation

Required columns, including spelling and underscores:

```text
Task_ID, Task_Name, Task_Date, Start_Time, Duration_Minutes, Work_Zone,
Task_Intensity, Number_of_Workers, Worker_Team, Equipment_Required,
Vehicle_Required, Deadline, Can_Be_Moved, Outdoor_Task
```

Validation checks file type, all columns, dates/times, positive durations and worker counts, unique Task IDs, exact seeded zone names, intensity values, and Yes/No flags. Upload is atomic: any invalid row rejects the workbook, and every error is returned with row/field context.

Samples:

- [`sample_schedule.xlsx`](sample_data/sample_schedule.xlsx): 10 valid prototype tasks.
- [`invalid_schedule.xlsx`](sample_data/invalid_schedule.xlsx): missing task name, unknown zone, duplicate Task ID, and zero duration.
- [`sample_weather.json`](sample_data/sample_weather.json): one offline hourly day.

Regenerate the workbooks with `python scripts/create_sample_workbooks.py` (no third-party dependency is needed by the generator).

## Authoritative scoring

`app/constants.py` contains the weights, thresholds, warnings, protection distances, workday bounds, and recommendation penalties. `app/services/scoring_service.py` is the sole score implementation.

The brief specifies category scores but not the boundaries for deriving a weather category. The prototype therefore uses a documented, configurable apparent-heat proxy:

```text
temperature + max(humidity - 40, 0) × 0.05 + UV × 0.25
```

Boundaries are 27 / 33 / 39 / 45 °C-equivalent for Cooler / Warm / Hot / Very hot / Extreme. Changing these constants does not affect the rest of the pipeline.

## Weather resilience

The fallback order is:

1. Open-Meteo live hourly forecast.
2. Weather already stored for this schedule or the same worksite/date.
3. Bundled sample hourly data.
4. Supervisor-provided points through `POST /api/v1/weather/manual`.

Every persisted point is labeled `Live`, `Stored`, `Sample`, or `Manual` and the label is included in the analysis response.

## Main API routes

- `POST /api/v1/worksites` — save worksite and seed the four specified zones.
- `POST /api/v1/schedules/validate` — validate an Excel upload without saving it.
- `POST /api/v1/schedules/upload` — validate, save, fetch weather, score, classify, check, and recommend.
- `POST /api/v1/weather/fetch/{schedule_id}` and `/weather/manual` — live/fallback and manual weather.
- `POST /api/v1/scores/calculate` — deterministic score calculation.
- `POST /api/v1/conflicts/check` — ordered worker/equipment/vehicle/zone/deadline/fixed/dependency checks.
- `POST /api/v1/tasks/{task_id}/recommendations` — rerun conflict-safe recommendation search.
- `POST /api/v1/explanations` and `/tasks/{task_id}/questions` — four explanation modes and grounded task Q&A.
- `POST /api/v1/recommendations/{id}/decision` — accept, reject, or constraint-check a supervisor modification.
- `GET /api/v1/schedules/{id}/analysis` — full weather/dashboard/task/comparison payload.

The generated OpenAPI document contains the exact request and response schemas.

## Gemini boundary

`explanation_service.py` allow-lists the only JSON fields Gemini can see: task/name/time/zone, original and revised score/level, verified reasons, availability flags, deadline status, or aggregated daily counts. The system instruction forbids calculation, invention, conflict overrides, task changes, medical-safety claims, and replacing official authority. A timeout, API error, empty response, or missing key returns a template explanation built from the same verified data.

Supported explanation types are `classification`, `recommendation`, `rejection`, `daily_summary`, and grounded `qa`.

## Tests

```powershell
pytest -q
```

The suite implements all 15 required scenarios and adds API/bootstrap plus committed-workbook smoke coverage. Tests use in-memory SQLite for isolation while production uses PostgreSQL through the same SQLAlchemy models.
