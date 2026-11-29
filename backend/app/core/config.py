"""Application settings, read from environment variables or the project's .env file."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).parents[3] / ".env"  # ReconX/.env


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str = "postgresql://reconx:reconx@localhost:5432/reconx"
    frontend_url: str = "http://localhost:5173"
    gemini_api_key: str = ""  # from Google AI Studio; the assistant is off without it
    gemini_model: str = "gemini-3.5-flash-lite"


settings = Settings()
