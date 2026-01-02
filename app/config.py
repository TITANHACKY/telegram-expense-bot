"""
Application configuration using Pydantic Settings
Loads environment variables from .env file
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    """Application settings"""

    # Application
    APP_NAME: str = "Expense Management Bot"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WEBHOOK_URL: str

    # Telegram
    TELEGRAM_TOKEN: str
    TELEGRAM_WEBHOOK_PATH: str = "/webhook/telegram"

    # Database
    DATABASE_URL: str
    DATABASE_URL_SYNC: str

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Email
    GMAIL_CLIENT_ID: str = ""
    GMAIL_CLIENT_SECRET: str = ""
    GMAIL_REFRESH_TOKEN: str = ""

    # Google Cloud
    GOOGLE_CLOUD_PROJECT: str = ""
    PUBSUB_TOPIC: str = ""
    PUBSUB_SUBSCRIPTION: str = ""

    # Security
    ENCRYPTION_KEY: str
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 10080

    # Google Sheets
    GOOGLE_SHEETS_CREDENTIALS_FILE: str = ""

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000"]

    # Background Jobs
    EMAIL_SYNC_INTERVAL_SECONDS: int = 60
    REMINDER_CHECK_INTERVAL_MINUTES: int = 60

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    # Feature Flags
    ENABLE_EMAIL_SYNC: bool = False
    ENABLE_GOOGLE_SHEETS_EXPORT: bool = False
    ENABLE_RECURRING_REMINDERS: bool = True

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=True
    )


# Create global settings instance
settings = Settings()
