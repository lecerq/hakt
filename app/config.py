"""Конфигурация приложения: параметры симуляции и внешнего AI."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Параметры, загружаемые из файла .env и переменных окружения."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    state_path: str = "data/road_state.json"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    simulator_interval_sec: float = 30.0
    anomaly_speed_kmh: float = 10.0
    anomaly_duration_min: float = 15.0


settings = Settings()  # Загруженные параметры приложения
