"""Pydantic-схемы для дорожного состояния, инцидентов и AI-анализа."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Priority(str, Enum):
    """Приоритет инцидента, используемый для сортировки и визуализации."""

    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class RoadSegment(BaseModel):
    """Сегмент дороги с текущими метриками скорости и плотности."""

    id: str
    name: str
    avg_speed_kmh: float = Field(ge=0)
    flow_density: float = Field(ge=0, le=1)
    violations_count: int = Field(ge=0)


class VehiclePosition(BaseModel):
    """Позиция транспортного средства с задержкой по расписанию."""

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
    """Текущее состояние дорожной сети для отображения и анализа."""

    updated_at: datetime
    segments: list[RoadSegment]
    vehicles: list[VehiclePosition]
    map_congestion: MapCongestion


class Incident(BaseModel):
    """Правило-основанный инцидент, который отображается в списке событий."""

    id: str
    title: str
    priority: Priority
    segment_id: str
    detail: str


class AIInsight(BaseModel):
    """Структура ответа AI: что происходит, насколько плохо, что делать."""

    what: str
    how_bad: str
    what_to_do: str
    raw_analysis: str | None = None


class AnomalyContext(BaseModel):
    """Контекст аномалии, передаваемый в AI-слой для анализа."""

    segment_name: str
    segment_id: str
    avg_speed_kmh: float
    duration_exceeded_min: float
    flow_density: float
    map_snippet: dict[str, Any]
