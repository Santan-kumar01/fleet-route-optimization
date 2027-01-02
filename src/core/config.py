from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Fleet Route Optimization API"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = False

    database_url: str = Field(
        default="postgresql+asyncpg://postgres:password@localhost:5432/fleet_db"
    )

    jwt_secret_key: str = Field(
        default="development-only-change-this-secret"
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_settings(self):
        if self.environment.lower() == "production":
            if self.debug:
                raise ValueError(
                    "Debug mode must be disabled in production."
                )

            if (
                len(self.jwt_secret_key) < 32
                or self.jwt_secret_key
                == "development-only-change-this-secret"
            ):
                raise ValueError(
                    "Production JWT secret must be at least 32 characters "
                    "and must not use the development default."
                )

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
