"""История скоростей по сегментам для правил «длительность аномалии»."""

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass
class SpeedReading:
    ts: datetime
    speed_kmh: float


class SpeedHistory:
    def __init__(self, max_age_minutes: float = 30.0) -> None:
        self._max_age = timedelta(minutes=max_age_minutes)
        self._by_segment: dict[str, deque[SpeedReading]] = defaultdict(
            lambda: deque(maxlen=2000)
        )

    def record(self, segment_id: str, speed_kmh: float, ts: datetime | None = None) -> None:
        t = ts or datetime.now(timezone.utc)
        dq = self._by_segment[segment_id]
        dq.append(SpeedReading(ts=t, speed_kmh=speed_kmh))
        self._prune(segment_id, t)

    def _prune(self, segment_id: str, now: datetime) -> None:
        dq = self._by_segment[segment_id]
        cutoff = now - self._max_age
        while dq and dq[0].ts < cutoff:
            dq.popleft()

    def duration_below(
        self, segment_id: str, threshold_kmh: float, now: datetime | None = None
    ) -> float:
        """Минуты с начала текущего непрерывного интервала со скоростью < threshold."""
        now = now or datetime.now(timezone.utc)
        self._prune(segment_id, now)
        dq = self._by_segment[segment_id]
        if not dq:
            return 0.0
        readings = list(dq)
        i = len(readings) - 1
        while i >= 0 and readings[i].speed_kmh < threshold_kmh:
            i -= 1
        if i == len(readings) - 1:
            return 0.0
        start_ts = readings[i + 1].ts if i >= 0 else readings[0].ts
        return (now - start_ts).total_seconds() / 60.0
