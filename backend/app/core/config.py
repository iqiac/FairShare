from pathlib import Path

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).parents[3] / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    DB_HOST: str = Field(..., description="Required, set in .env")
    DB_PORT: int = Field(..., description="Required, set in .env")
    DB_NAME: str = Field(..., description="Required, set in .env")
    DB_USER: str = Field(..., description="Required, set in .env")
    DB_PASSWORD: str = Field(..., description="Required, set in .env")

    # App
    APP_ENV: str = "development"
    SECRET_KEY: str = Field(..., description="Required, set in .env")
    DEBUG: bool = True
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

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
