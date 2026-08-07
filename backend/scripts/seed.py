"""Seed the prototype worksite, zones, schedule, weather, assessments and recommendations."""
import asyncio
from datetime import datetime
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Schedule, WeatherRecord, WorkZone
from app.services.explanation_service import get_gemini_explanation
from app.services.recommendation_service import generate_recommendation, save_assessment
from app.services.seed_service import sample_task_rows, save_tasks, seed_worksite
from app.services.weather_service import fetch_weather, weather_for_time


async def seed() -> None:
    with SessionLocal() as db:
        worksite = seed_worksite(db)
        existing = db.scalar(select(Schedule).where(Schedule.worksite_id == worksite.id, Schedule.filename == "sample_schedule.xlsx"))
        if existing:
            print(f"Sample schedule already exists with id {existing.id}")
            return
        rows = sample_task_rows()
        schedule = Schedule(worksite_id=worksite.id, schedule_date=rows[0]["task_date"], filename="sample_schedule.xlsx")
        db.add(schedule)
        db.commit()
        db.refresh(schedule)
        tasks = save_tasks(db, schedule, rows)
        weather, source = await fetch_weather(db, schedule, force_sample=True)
        zones = list(db.scalars(select(WorkZone).where(WorkZone.worksite_id == worksite.id)).all())
        recommendation_count = 0
        for task in tasks:
            moment = datetime.combine(task.task_date, task.start_time)
            assessment = save_assessment(db, task, weather_for_time(weather, moment))
            recommendations = generate_recommendation(db, task, assessment, weather, zones)
            recommendation_count += len(recommendations)
            for recommendation in recommendations:
                recommendation.gemini_explanation, _ = await get_gemini_explanation("recommendation", recommendation.verified_payload)
        db.commit()
        print(f"Seeded schedule {schedule.id}: {len(tasks)} tasks, {len(weather)} {source} weather points, {recommendation_count} recommendations")


if __name__ == "__main__":
    asyncio.run(seed())
