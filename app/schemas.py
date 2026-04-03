from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Priority(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class RoadSegment(BaseModel):
    id: str
    name: str
    avg_speed_kmh: float = Field(ge=0)
    flow_density: float = Field(ge=0, le=1)
    violations_count: int = Field(ge=0)


class VehiclePosition(BaseModel):
    vehicle_id: str
    route: str
    lat: float
    lon: float
    schedule_delay_min: float


class MapCongestion(BaseModel):
    """Заторы в баллах (0–10), по ключевым зонам."""

    al_farabi: int = Field(ge=0, le=10)
    abay: int = Field(ge=0, le=10)
    saina_rayimbek: int = Field(ge=0, le=10)


class RoadState(BaseModel):
    updated_at: datetime
    segments: list[RoadSegment]
    vehicles: list[VehiclePosition]
    map_congestion: MapCongestion


class Incident(BaseModel):
    id: str
    title: str
    priority: Priority
    segment_id: str
    detail: str


class AIInsight(BaseModel):
    what: str
    how_bad: str
    what_to_do: str
    raw_analysis: str | None = None


class AnomalyContext(BaseModel):
    segment_name: str
    segment_id: str
    avg_speed_kmh: float
    duration_exceeded_min: float
    flow_density: float
    map_snippet: dict[str, Any]
