"""Alkalmazás konfiguráció — Pydantic Settings alapú .env olvasás."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Alkalmazás globális beállításai.

    A .env fájlból vagy környezeti változókból olvassa az értékeket.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Adatbázis beállítások
    database_url: str = "postgresql+asyncpg://kozpenzgraf:changeme_local@localhost:5432/kozpenzgraf"
    database_url_sync: str = (
        "postgresql+psycopg2://kozpenzgraf:changeme_local@localhost:5432/kozpenzgraf"
    )

    # Alkalmazás beállítások
    app_env: str = "development"
    app_debug: bool = True
    app_secret_key: str = "changeme_supersecret_key"
    app_cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Elasticsearch
    elasticsearch_url: str = "http://localhost:9200"
    elasticsearch_index_prefix: str = "kozpenzgraf"

    # EKR API (Közbeszerzési Hatóság)
    ekr_base_url: str = "https://ekr.gov.hu/portal/api"
    ekr_api_key: str = ""
    ekr_rate_limit: float = 1.0


settings = Settings()
