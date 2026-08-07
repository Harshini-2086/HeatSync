from __future__ import annotations

from datetime import date, datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..constants import SAMPLE_WEATHER
from ..models import Schedule, WeatherRecord


class OpenMeteoProvider:
    endpoint = "https://api.open-meteo.com/v1/forecast"

    async def hourly(self, latitude: float, longitude: float, day: date) -> list[dict]:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": day.isoformat(),
            "end_date": day.isoformat(),
            "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,uv_index",
            "timezone": "auto",
        }
        async with httpx.AsyncClient(timeout=7.0) as client:
            response = await client.get(self.endpoint, params=params)
            response.raise_for_status()
            payload = response.json()["hourly"]
        return [
            {
                "recorded_at": datetime.fromisoformat(timestamp),
                "temperature_c": float(payload["temperature_2m"][index]),
                "humidity_pct": float(payload["relative_humidity_2m"][index]),
                "wind_kph": float(payload["wind_speed_10m"][index]),
                "uv_index": float(payload["uv_index"][index] or 0),
                "source": "Live",
            }
            for index, timestamp in enumerate(payload["time"])
        ]


def sample_weather(day: date) -> list[dict]:
    return [
        {
            "recorded_at": datetime.combine(day, datetime.min.time()).replace(hour=point["hour"]),
            "temperature_c": point["temperature_c"],
            "humidity_pct": point["humidity_pct"],
            "wind_kph": point["wind_kph"],
            "uv_index": point["uv_index"],
            "source": "Sample",
        }
        for point in SAMPLE_WEATHER
    ]


async def fetch_weather(
    db: Session,
    schedule: Schedule,
    provider: OpenMeteoProvider | None = None,
    force_sample: bool = False,
) -> tuple[list[WeatherRecord], str]:
    existing = db.scalars(
        select(WeatherRecord).where(WeatherRecord.schedule_id == schedule.id).order_by(WeatherRecord.recorded_at)
    ).all()
    if existing:
        for record in existing:
            record.source = "Stored"
        db.commit()
        return list(existing), "Stored"

    raw_points: list[dict] | None = None
    if not force_sample:
        try:
            worksite = schedule.worksite
            raw_points = await (provider or OpenMeteoProvider()).hourly(
                worksite.latitude,
                worksite.longitude,
                schedule.schedule_date,
            )
        except Exception:
            raw_points = None

    if not raw_points:
        previously_stored = db.scalars(
            select(WeatherRecord)
            .join(Schedule, WeatherRecord.schedule_id == Schedule.id)
            .where(
                Schedule.worksite_id == schedule.worksite_id,
                Schedule.schedule_date == schedule.schedule_date,
                Schedule.id != schedule.id,
            )
            .order_by(WeatherRecord.recorded_at)
        ).all()
        if previously_stored:
            raw_points = [
                {
                    "recorded_at": record.recorded_at,
                    "temperature_c": record.temperature_c,
                    "humidity_pct": record.humidity_pct,
                    "wind_kph": record.wind_kph,
                    "uv_index": record.uv_index,
                    "source": "Stored",
                }
                for record in previously_stored
            ]

    # Stored was checked first. The bundled sample keeps the system usable offline;
    # callers can replace it using the manual-weather endpoint.
    if not raw_points:
        raw_points = sample_weather(schedule.schedule_date)

    records = [WeatherRecord(schedule_id=schedule.id, **point) for point in raw_points]
    db.add_all(records)
    db.commit()
    for record in records:
        db.refresh(record)
    return records, records[0].source if records else "Manual"


def weather_for_time(records: list[WeatherRecord], moment: datetime) -> WeatherRecord:
    if not records:
        raise ValueError("No weather records are available")
    return min(records, key=lambda record: abs((record.recorded_at - moment).total_seconds()))
