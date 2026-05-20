from pathlib import Path

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).parents[3] / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "fairshare"
    DB_USER: str = "fairshare"
    DB_PASSWORD: str = Field(..., description="Required, set in .env")

    # App
    APP_ENV: str = "development"
    SECRET_KEY: str = Field(..., description="Required, set in .env")
    DEBUG: bool = True

    @computed_field
    @property
    def database_url(self) -> str:
        """SQLAlchemy engine at runtime"""
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    @computed_field
    @property
    def database_url_sync(self) -> str:
        """Sync URL used only by Alembic migrations."""
        return f"postgresql+psycopg2://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


settings = Settings()
