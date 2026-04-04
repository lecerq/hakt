"""Имитация датчиков и карт: каждые N секунд обновляет JSON состояния."""

import asyncio
import random
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.history import SpeedHistory
from app.schemas import MapCongestion, RoadSegment, RoadState, VehiclePosition
from app.state_store import read_state, write_state


def _clamp(x: float, lo: float, hi: float) -> float:
    """Ограничивает значение в указанном диапазоне."""
    return max(lo, min(hi, x))


def _jitter(base: float, spread: float) -> float:
    """Добавляет небольшую случайную погрешность к базовому значению."""
    return base + random.uniform(-spread, spread)


# Счётчик тиков «затора» для демо: ~30 с × 40 = 20 мин низкой скорости на ВОАД
_jam_ticks_remaining: int = 0


async def run_simulator_loop(
    state_path: Path, history: SpeedHistory, stop_event: asyncio.Event
) -> None:
    """Фоновая задача: обновление road_state.json."""
    interval = settings.simulator_interval_sec
    global _jam_ticks_remaining
    while not stop_event.is_set():
        try:
            state = read_state(state_path)
            now = datetime.now(timezone.utc)

            if _jam_ticks_remaining <= 0 and random.random() < 0.12:
                _jam_ticks_remaining = random.randint(35, 45)

            new_segments: list[RoadSegment] = []
            for seg in state.segments:
                # Имитация ДТП / затора на ВОАД: длительно низкая скорость
                if seg.id == "voad" and _jam_ticks_remaining > 0:
                    speed = _clamp(_jitter(7, 2), 3, 15)
                    density = _clamp(_jitter(0.9, 0.05), 0, 1)
                elif random.random() < 0.08:
                    speed = _clamp(_jitter(6, 3), 3, 120)
                    density = _clamp(_jitter(0.88, 0.08), 0, 1)
                else:
                    speed = _clamp(_jitter(seg.avg_speed_kmh, 8), 5, 90)
                    density = _clamp(_jitter(seg.flow_density, 0.12), 0, 1)
                viol = max(0, int(seg.violations_count + random.randint(-1, 2)))
                new_segments.append(
                    RoadSegment(
                        id=seg.id,
                        name=seg.name,
                        avg_speed_kmh=round(speed, 1),
                        flow_density=round(density, 2),
                        violations_count=viol,
                    )
                )

            vehicles: list[VehiclePosition] = []
            for v in state.vehicles:
                vehicles.append(
                    VehiclePosition(
                        vehicle_id=v.vehicle_id,
                        route=v.route,
                        lat=round(v.lat + random.uniform(-0.002, 0.002), 6),
                        lon=round(v.lon + random.uniform(-0.002, 0.002), 6),
                        schedule_delay_min=round(
                            _clamp(v.schedule_delay_min + random.uniform(-1.5, 1.5), -5, 30),
                            1,
                        ),
                    )
                )

            mc = state.map_congestion
            new_mc = MapCongestion(
                al_farabi=int(_clamp(mc.al_farabi + random.randint(-1, 1), 0, 10)),
                abay=int(_clamp(mc.abay + random.randint(-1, 1), 0, 10)),
                saina_rayimbek=int(_clamp(mc.saina_rayimbek + random.randint(-1, 1), 0, 10)),
            )

            new_state = RoadState(
                updated_at=now,
                segments=new_segments,
                vehicles=vehicles,
                map_congestion=new_mc,
            )
            write_state(state_path, new_state)
            for seg in new_segments:
                history.record(seg.id, seg.avg_speed_kmh, now)
            if _jam_ticks_remaining > 0:
                _jam_ticks_remaining -= 1
        except Exception:
            # не роняем цикл симулятора
            pass

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
            break
        except asyncio.TimeoutError:
            continue
