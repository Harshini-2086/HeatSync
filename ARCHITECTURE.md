# HeatSync AI architecture

## Authoritative data flow

```text
Android / React Native
  │  HTTPS REST: worksite, Excel upload, decisions, questions
  ▼
FastAPI
  validate → persist → weather → score → classify → conflict-check → recommend
  │                              │
  │                              └─ hard constraints always checked before an option is returned
  │
  ├─ PostgreSQL: source data, assessments, verified options, supervisor decisions
  │
  └─ verified allow-listed JSON only
         ▼
      Gemini API ── plain-language explanation only
         │          no calculations, inventions, overrides, or safety declarations
         └──────────────► FastAPI response ► Android supervisor review
```

FastAPI is authoritative. The Android app renders results and records a human decision. Gemini is a presentation layer; a deterministic template replaces it whenever the call fails or times out.

## Pipeline

1. The app sends a `.xlsx` workbook to `/schedules/validate`. Every row is checked; no row is silently dropped.
2. `/schedules/upload` repeats validation atomically, creates the schedule/tasks, and requests Open-Meteo hourly data for worksite latitude/longitude.
3. Weather fallback is Live → same schedule/worksite-date Stored → bundled Sample. Manual points remain available through a dedicated route.
4. The backend selects the nearest hourly record for each task and calculates the configured formula: weather + intensity + zone + duration + worker − protections, capped at 0–100.
5. The score is classified Low / Moderate / High / Critical with the exact warning text from the brief.
6. For High/Critical tasks the scheduler explores, in order: earlier time, later time, safer zone, lighter-task swap, split sessions, breaks, workers, flexible delay, manual review.
7. Before an option becomes a recommendation, checks run in this order: worker, equipment, vehicle, zone capacity, deadline, fixed time, dependency. Hard-constraint failures remove the candidate.
8. Remaining candidates are ranked by concern reduction minus conflict, delay, resource-change, and disruption penalties. At most two are stored per flagged task.
9. Gemini receives only `task_name`, original/recommended time and zone, original/revised score and level, `main_reasons`, availability flags, and `deadline_met` (or the equivalent allow-listed daily/rejection fields).
10. Accept/reject is stored. A supervisor modification is conflict-checked and rescored before it can be stored as `Modified`.

## PostgreSQL tables

| Table | Stored responsibility |
|---|---|
| `worksites` | One prototype site's name, city, coordinates, and working hours. |
| `work_zones` | Four zone definitions: shade, surface, airflow, water/rest distances, and concurrent-task capacity. |
| `schedules` | Daily upload identity, worksite/date, filename, status, and creation time. |
| `tasks` | Validated source task, resources, timing, deadline, movability, worker factor, dependencies, and planned controls. |
| `weather_records` | Hourly temperature, humidity, wind, UV, timestamp, and Live/Stored/Manual/Sample label. |
| `risk_assessments` | One authoritative task score/level, component breakdown, main reasons, warning, and weather-record reference. |
| `recommendations` | Type, original/recommended time and zone, original/revised score, ranking score, conflict result, backend reason, verified Gemini payload/explanation, and supervisor decision/note. |

Alembic owns schema evolution. Foreign keys cascade schedule/worksite deletion to their dependent prototype data, while the application exposes no delete route.

## Modules and extension points

- `constants.py`: tunable score weights, thresholds, distances, warnings, workday bounds, and ranking penalties.
- `excel_service.py`: strict workbook parsing and normalized rows.
- `weather_service.py`: swappable `OpenMeteoProvider`, persistence, and offline fallback.
- `scoring_service.py`: pure deterministic scoring and classification.
- `conflict_service.py`: ordered overlap/resource/deadline/fixed/dependency checks.
- `recommendation_service.py`: candidate generation, verification, ranking, and stored payload.
- `explanation_service.py`: allow-list, Gemini call, four explanation families plus Q&A, and templates.
- `main.py`: Pydantic-backed REST orchestration and OpenAPI.

## Prototype boundary

This repository intentionally contains no authentication, multi-worksite administration, medical clearance, alerting, payroll, worker health profiles, or automatic schedule execution. It covers one worksite, four zones, one daily schedule, two teams, a small resource pool, one vehicle, and explicit supervisor decisions.
