from __future__ import annotations

import json
from typing import Any

import httpx

from ..config import get_settings


ALLOWED_VERIFIED_FIELDS = {
    "task_name",
    "original_time",
    "recommended_time",
    "original_zone",
    "recommended_zone",
    "original_score",
    "revised_score",
    "original_level",
    "revised_level",
    "main_reasons",
    "availability_flags",
    "deadline_met",
    "tasks_by_level",
    "tasks_needing_attention",
    "highest_concern_task",
    "rejected_option",
    "rejection_reasons",
}


def sanitize_verified_data(data: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in data.items() if key in ALLOWED_VERIFIED_FIELDS}


def template_explanation(explanation_type: str, data: dict[str, Any], question: str | None = None) -> str:
    task = data.get("task_name", "This task")
    reasons = data.get("main_reasons") or []
    reason_text = "; ".join(str(reason) for reason in reasons[:3])
    if explanation_type == "classification":
        return f"{task} is classified {data.get('original_level')} with a concern score of {data.get('original_score')}. {reason_text}. A supervisor should review the verified controls and applicable safety rules."
    if explanation_type == "recommendation":
        destination = data.get("recommended_time") or data.get("recommended_zone") or "the proposed control"
        return f"For {task}, the verified option {destination} changes the concern score from {data.get('original_score')} to {data.get('revised_score')}. No listed conflict is present and deadline met is {data.get('deadline_met')}. The supervisor makes the final decision."
    if explanation_type == "rejection":
        rejected = data.get("rejected_option", "That option")
        rejection_reasons = "; ".join(data.get("rejection_reasons") or ["a verified constraint was not met"])
        return f"{rejected} was not recommended for {task} because {rejection_reasons}."
    if explanation_type == "daily_summary":
        return f"The verified daily analysis found {data.get('tasks_needing_attention', 0)} tasks needing attention. Counts by level: {data.get('tasks_by_level', {})}. The supervisor should review the highest-concern items first."
    prefix = f"In response to '{question}': " if question else ""
    return f"{prefix}{task} has a verified score of {data.get('original_score')} ({data.get('original_level')}). {reason_text}. I can only explain the supplied analysis; I cannot declare the task medically safe."


async def get_gemini_explanation(
    explanation_type: str,
    verified_data: dict[str, Any],
    question: str | None = None,
) -> tuple[str, str]:
    clean_data = sanitize_verified_data(verified_data)
    settings = get_settings()
    if not settings.google_api_key:
        return template_explanation(explanation_type, clean_data, question), "Template"

    system_prompt = (
        "You are the explanation layer for HeatSync AI. Use only the verified JSON supplied. "
        "Never calculate or alter scores, invent weather or task data, ignore conflicts, alter task data, "
        "declare a task medically safe, or replace the supervisor, safety officer, or official rules. "
        "Explain clearly in at most 90 words and state that the supervisor makes the final decision."
    )
    user_payload = {"explanation_type": explanation_type, "verified_backend_json": clean_data}
    if question:
        user_payload["question"] = question
    try:
        model = settings.gemini_model.removeprefix("models/")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps(user_payload, default=str)}]}],
            "generationConfig": {"maxOutputTokens": 220, "temperature": 0.2},
        }
        async with httpx.AsyncClient(timeout=settings.gemini_timeout_seconds) as client:
            response = await client.post(url, headers={"x-goog-api-key": settings.google_api_key}, json=body)
            response.raise_for_status()
        payload = response.json()
        parts = payload.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "".join(str(part.get("text", "")) for part in parts).strip()
        if not text:
            raise ValueError("Gemini returned an empty explanation")
        return text, "Gemini"
    except Exception:
        return template_explanation(explanation_type, clean_data, question), "Template"
