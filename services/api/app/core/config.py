from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "SnakeSense API"
    APP_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: Literal["development", "test", "production"] = "development"

    DATABASE_URL: str = "sqlite:///./snakesense_dev.db"
    REDIS_URL: str = "redis://localhost:6379/0"

    JWT_SECRET_KEY: str = "dev-insecure-change-me-in-production-64-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Configurable clinical/operational thresholds
    STOCK_FRESHNESS_HOURS: int = 24
    EXPIRY_ALERT_DAYS: int = 30
    DEFAULT_SEARCH_RADIUS_KM: float = 100.0

    # Optional OSRM routing endpoint
    OSRM_BASE_URL: str = ""

    # Pluggable SMS provider
    SMS_PROVIDER: Literal["console", "webhook", "twilio"] = "console"
    SMS_WEBHOOK_URL: str = ""
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""
    EMERGENCY_DISPATCH_SMS: str = ""

    # Static clinician-reviewed guidance path
    GUIDANCE_FILE_PATH: str = ""

    # Phase 2 Optional Snake Identification config
    SNAKE_ID_WEIGHTS_PATH: str = ""
    SNAKE_ID_ONNX_PATH: str = ""
    SNAKE_ID_ABSTAIN_THRESHOLD: float = 0.40

    # Phase A: 108 Dispatch Adapter & DPDP Retention
    DISPATCH_108_MODE: Literal["mock", "webhook"] = "mock"
    DISPATCH_108_WEBHOOK_URL: str = ""
    DATA_RETENTION_DAYS: int = 90

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def resolved_guidance_path(self) -> Path:
        if self.GUIDANCE_FILE_PATH:
            p = Path(self.GUIDANCE_FILE_PATH)
            if p.exists():
                return p
        # Resolve relative to repo root: services/api/app/core/config.py -> snakesense/content/first_aid/guidance.v1.json
        candidates = [
            Path(__file__).resolve().parents[4] / "content" / "first_aid" / "guidance.v1.json",
            Path(__file__).resolve().parents[2] / "content" / "first_aid" / "guidance.v1.json",
            Path("/app/content/first_aid/guidance.v1.json"),
        ]
        for c in candidates:
            if c.exists():
                return c
        return candidates[0]


@lru_cache
def get_settings() -> Settings:
    return Settings()
