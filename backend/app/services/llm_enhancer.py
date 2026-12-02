from __future__ import annotations

import json
import urllib.request
from typing import Optional

from app.config import settings
from app.models import LanguageCode


def optionally_enhance_answer(
    query: str,
    draft_answer: str,
    language: LanguageCode,
    agent_name: str,
) -> tuple[str, bool]:
    """
    If LLM_API_KEY is configured, polish the grounded draft response while preserving facts.
    Otherwise returns (draft_answer, False) with zero external LLM dependency.
    """
    if not settings.llm_api_key:
        return draft_answer, False

    lang_label = "Swahili (Kiswahili)" if language == "sw" else "English"
    system_prompt = (
        f"You are {agent_name}, a helpful smallholder agricultural assistant. "
        f"Rewrite the grounded draft answer clearly and warmly in {lang_label}. "
        "Keep every number, price, temperature, percentage, and recommendation accurate. Do not invent facts."
    )
    user_prompt = f"Farmer question: {query}\n\nGrounded draft:\n{draft_answer}"

    try:
        if settings.llm_provider == "openai":
            url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
            payload = json.dumps(
                {
                    "model": settings.llm_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {settings.llm_api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content: Optional[str] = data["choices"][0]["message"]["content"]
                if content and content.strip():
                    return content.strip(), True
    except Exception:
        pass

    return draft_answer, False
