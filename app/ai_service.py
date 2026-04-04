"""ИИ-слой: при срабатывании триггера — срез данных и ответ (LLM или заглушка)."""

import json
from typing import Any

import httpx

from app.config import settings
from app.schemas import AIInsight, AnomalyContext


def _mock_insight(ctx: AnomalyContext) -> AIInsight:
    """Генерирует простой локальный ответ без внешнего LLM."""
    bad = "критично" if ctx.avg_speed_kmh < 7 else "существенно"
    return AIInsight(
        what=(
            f"На участке «{ctx.segment_name}» зафиксирована затяжная низкая скорость "
            f"({ctx.avg_speed_kmh:.1f} км/ч), плотность потока {ctx.flow_density:.0%}."
        ),
        how_bad=(
            f"Ситуация {bad}: при текущей динамике риск распространения заторов на соседние улицы "
            f"в течение ~15–25 минут (оценка по правилам MVP)."
        ),
        what_to_do=(
            f"Рекомендуется пересмотреть фазы светофоров на развязке "
            f"«{ctx.segment_name}» (+10–15 с на основном направлении), "
            f"проверить инциденты (ДТП/полоса) и при необходимости скорректировать маршруты ОТ."
        ),
        raw_analysis=None,
    )


async def _openai_insight(ctx: AnomalyContext) -> AIInsight | None:
    """Запрашивает ответ у OpenAI, если ключ настроен, иначе возвращает None."""
    key = settings.openai_api_key
    if not key:
        return None

    payload: dict[str, Any] = {
        "model": settings.openai_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Ты аналитик дорожного трафика Алматы. Ответь кратко на русском, "
                    "три блока: Что происходит, Насколько плохо, Что делать. Без воды."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "context": ctx.model_dump(),
                        "task": "Дай три коротких абзаца для диспетчера.",
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "temperature": 0.3,
    }
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            "https://api.openai.com/v1/chat/completions",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        data = r.json()
        text = data["choices"][0]["message"]["content"].strip()

    # Парсим грубо три части или кладём всё в what
    parts = [p.strip() for p in text.split("\n\n") if p.strip()]
    if len(parts) >= 3:
        return AIInsight(what=parts[0], how_bad=parts[1], what_to_do=parts[2], raw_analysis=text)
    return AIInsight(what=text, how_bad="", what_to_do="", raw_analysis=text)


async def analyze_anomaly(ctx: AnomalyContext) -> AIInsight:
    """Возвращает анализ аномалии: сначала через OpenAI, при ошибке — локальную заглушку."""
    try:
        llm = await _openai_insight(ctx)
        if llm:
            return llm
    except Exception:
        pass
    return _mock_insight(ctx)
