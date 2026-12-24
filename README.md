# HeatSync AI

A decision-support prototype for scheduling outdoor work safely in the heat. HeatSync reads a daily work schedule from Excel, combines it with hourly weather and work-zone conditions, scores each task for heat concern, and suggests safer alternatives. The supervisor makes every final decision.

## Features

- **Excel upload with row-level validation**: one invalid row rejects the file and reports exactly what to fix.
- **Deterministic concern scores** from 0 to 100, classified as Low, Moderate, High or Critical.
- **Conflict-checked recommendations**: worker, equipment, vehicle, zone, deadline and dependency constraints are checked before an option is shown.
- **Plain-language explanations from Gemini**, which only sees verified results and can't change a score. A template takes over if the call fails.
- **Weather fallback**: live Open-Meteo data, then stored data, then a bundled sample.

## Tech stack

| Layer | Technology |
|---|---|
| Mobile | React Native, Expo, TypeScript |
| Backend | Python, FastAPI, SQLAlchemy, Alembic |
| Database | PostgreSQL |
| AI and data | Gemini API, Open-Meteo |

## How it works

```text
Excel schedule -> validate -> add weather -> score -> check conflicts -> recommend -> supervisor decides
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full data flow, scoring pipeline and table design.

## Getting started

1. Start PostgreSQL and the API by following the [backend guide](backend/README.md).
2. Load the demo data with `POST /api/v1/sample/bootstrap`.
3. Run the Android app by following the [mobile guide](mobile/README.md), then choose **Use sample data**.

## Project structure

```text
backend/   FastAPI service, scoring and recommendation logic, migrations, tests
mobile/    React Native Android client
```

## Scope

This is a prototype for one worksite and one daily schedule. It has no authentication and isn't a substitute for medical or safety advice.
