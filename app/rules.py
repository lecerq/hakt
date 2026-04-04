"""Правила: аномалия при длительной низкой скорости на ключевом участке."""

from datetime import datetime, timezone

from app.config import settings
from app.history import SpeedHistory
from app.schemas import AnomalyContext, Incident, Priority, RoadState


def ingest_speeds(state: RoadState, history: SpeedHistory) -> None:
    """Сохраняет текущие средние скорости сегментов в историю для последующего анализа."""
    now = datetime.now(timezone.utc)
    for seg in state.segments:
        history.record(seg.id, seg.avg_speed_kmh, now)


def evaluate_anomalies(state: RoadState, history: SpeedHistory) -> tuple[list[Incident], list[AnomalyContext]]:
    """Оценивает состояние и возвращает инциденты и контексты аномалий."""
    incidents: list[Incident] = []
    contexts: list[AnomalyContext] = []
    threshold = settings.anomaly_speed_kmh
    need_min = settings.anomaly_duration_min

    seg_by_id = {s.id: s for s in state.segments}
    mc = state.map_congestion.model_dump()

    for seg in state.segments:
        duration = history.duration_below(seg.id, threshold)
        if duration < need_min:
            continue

        priority = Priority.HIGH if seg.avg_speed_kmh < 7 else Priority.MEDIUM
        title = f"Низкая скорость на {seg.name}"
        detail = (
            f"Средняя скорость {seg.avg_speed_kmh:.1f} км/ч ниже {threshold:.0f} км/ч "
            f"уже ~{duration:.0f} мин (порог {need_min:.0f} мин)."
        )
        incidents.append(
            Incident(
                id=f"anom-{seg.id}",
                title=title,
                priority=priority,
                segment_id=seg.id,
                detail=detail,
            )
        )
        s = seg_by_id[seg.id]
        contexts.append(
            AnomalyContext(
                segment_name=s.name,
                segment_id=s.id,
                avg_speed_kmh=s.avg_speed_kmh,
                duration_exceeded_min=duration,
                flow_density=s.flow_density,
                map_snippet=mc,
            )
        )

    # Доп. эвристика: сильный затор по карте
    if mc.get("saina_rayimbek", 0) >= 8 and seg_by_id.get("saina_rayimbek"):
        s = seg_by_id["saina_rayimbek"]
        if not any(i.segment_id == "saina_rayimbek" for i in incidents):
            incidents.append(
                Incident(
                    id="map-saina",
                    title="Высокая загрузка: Саина–Райымбек",
                    priority=Priority.MEDIUM,
                    segment_id="saina_rayimbek",
                    detail=f"Балл затора {mc['saina_rayimbek']}/10, плотность {s.flow_density:.0%}.",
                )
            )

    incidents.sort(key=lambda x: (x.priority != Priority.HIGH, x.priority != Priority.MEDIUM))
    return incidents, contexts
