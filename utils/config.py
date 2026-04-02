"""Configuración centralizada desde variables de entorno."""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Base de datos
    DATABASE_URL: str = "postgresql://lead_user:lead_pass@localhost:5432/leads_db"

    # n8n — Webhooks de disparo de workflows
    N8N_PIPELINE_WEBHOOK_URL: str = ""
    N8N_CSV_WEBHOOK_URL: str = ""

    # OpenAI
    OPENAI_API_KEY: str

    # Email (SMTP)
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = ""
    EMAIL_NOTIFICACION_DESTINO: str = ""

    # CRM (HubSpot)
    HUBSPOT_API_KEY: str = ""
    HUBSPOT_PORTAL_ID: str = ""

    # Slack
    SLACK_WEBHOOK_URL: str = ""

    # App
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    API_SECRET_KEY: str = "cambiar-en-produccion"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
