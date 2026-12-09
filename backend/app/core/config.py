from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    app_env: str = "development"
    app_name: str = "Automated Curriculum Design System"
    secret_key: str = "dev-insecure-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    database_url: str = "sqlite:///./data/curriculum.db"

    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_fast_model: str = "openai/gpt-oss-20b"
    groq_strong_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: int = 60

    chroma_persist_dir: str = "./data/chroma"
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    public_app_url: str = ""

    daily_generations_per_user: int = 50
    daily_regenerations_per_user: int = 100

    mlflow_enabled: bool = True
    mlflow_tracking_uri: str = "sqlite:///./data/mlflow.db"
    mlflow_experiment_name: str = "curriculum-forge"

    external_search_enabled: bool = True
    serper_api_key: str = ""
    web_search_timeout_seconds: int = 8

    google_client_id: str = ""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def sqlite_data_dir(self) -> Path | None:
        if self.database_url.startswith("sqlite:///"):
            db_path = self.database_url.removeprefix("sqlite:///")
            if db_path != ":memory:":
                return Path(db_path).parent
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
