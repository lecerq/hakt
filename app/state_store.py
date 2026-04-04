"""Чтение/запись состояния трафика в JSON-файл и инициализация стартовых данных."""

import json
from datetime import datetime, timezone
from pathlib import Path

from app.schemas import MapCongestion, RoadSegment, RoadState, VehiclePosition


def _utc_now() -> datetime:
    """Возвращает текущее время в UTC."""
    return datetime.now(timezone.utc)


def ensure_initial_state(path: Path) -> None:
    """Создаёт начальный JSON-состояния, если файла ещё нет."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return
    state = RoadState(
        updated_at=_utc_now(),
        segments=[
            RoadSegment(
                id="voad",
                name="ВОАД",
                avg_speed_kmh=45.0,
                flow_density=0.35,
                violations_count=0,
            ),
            RoadSegment(
                id="al_farabi",
                name="Аль-Фараби",
                avg_speed_kmh=38.0,
                flow_density=0.42,
                violations_count=1,
            ),
            RoadSegment(
                id="abay",
                name="Абая",
                avg_speed_kmh=32.0,
                flow_density=0.55,
                violations_count=2,
            ),
            RoadSegment(
                id="saina_rayimbek",
                name="Саина–Райымбек",
                avg_speed_kmh=28.0,
                flow_density=0.62,
                violations_count=3,
            ),
        ],
        vehicles=[
            VehiclePosition(
                vehicle_id="bus-101",
                route="12",
                lat=43.2380,
                lon=76.9456,
                schedule_delay_min=2.5,
            ),
            VehiclePosition(
                vehicle_id="trol-44",
                route="9",
                lat=43.2520,
                lon=76.9280,
                schedule_delay_min=-1.0,
            ),
        ],
        map_congestion=MapCongestion(al_farabi=4, abay=5, saina_rayimbek=6),
    )
    write_state(path, state)


def read_state(path: Path) -> RoadState:
    """Считывает состояние из JSON и возвращает валидную модель RoadState."""
    ensure_initial_state(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["updated_at"] = datetime.fromisoformat(raw["updated_at"])
    return RoadState.model_validate(raw)


def write_state(path: Path, state: RoadState) -> None:
    """Сохраняет состояние в JSON через атомарную временную запись."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    data = state.model_dump(mode="json")
    data["updated_at"] = state.updated_at.isoformat()
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
