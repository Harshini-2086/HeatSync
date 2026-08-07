# HeatSync AI

HeatSync AI is a working decision-support prototype for daily outdoor-work scheduling. It validates an Excel schedule, combines it with hourly weather and work-zone conditions, calculates deterministic concern scores, checks hard scheduling constraints, ranks safer alternatives, and leaves every schedule decision to the supervisor.

- [`backend`](backend/README.md): FastAPI, PostgreSQL, SQLAlchemy/Alembic, Excel/weather/scoring/recommendation pipeline, Gemini explanation boundary, and tests.
- [`mobile`](mobile/README.md): React Native Android client with all eight requested screens.
- [`ARCHITECTURE.md`](ARCHITECTURE.md): data flow, responsibility boundaries, recommendation logic, and table ownership.

The fastest demo path is to start PostgreSQL and the API, call `POST /api/v1/sample/bootstrap`, then run the Android app and choose **Use sample data**.
