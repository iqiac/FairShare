from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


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
    APP_ENV: str = "production"  # Must be overriden for development
    SECRET_KEY: str = Field(..., min_length=32, description="Required, set in .env")
    DEBUG: bool = False
    # 30 days: stay logged in on a phone
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 30
    COOKIE_SECURE: bool = True

    @property
    def database_url(self) -> URL:
        """SQLAlchemy engine at runtime"""
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.DB_USER,
            password=self.DB_PASSWORD,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        )

    @model_validator(mode="after")
    def no_dev_secret_outside_development(self):
        # Development key is public (backend/dev.nix), so it must never sign real tokens
        if self.APP_ENV not in ("development", "test") and self.SECRET_KEY.startswith(
            "dev-only"
        ):
            raise ValueError("SECRET_KEY is the public development key")
        return self


settings = Settings()
