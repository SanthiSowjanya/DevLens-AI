"""Application configuration powered by Pydantic BaseSettings."""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DevLens AI"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = False

    database_url: str = "sqlite:///./devlens.db"
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://localhost:3000"
    )

    ai_provider: Literal["auto", "gemini", "openai", "local"] = "auto"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    max_code_chars: int = 60_000
    max_chat_message_chars: int = 4_000
    rate_limit_per_minute: int = 60

    @field_validator("ai_provider", mode="before")
    @classmethod
    def normalize_provider(cls, value: str) -> str:
        return value.strip().lower() if isinstance(value, str) else value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_provider(self) -> Literal["gemini", "openai", "local"]:
        if self.ai_provider == "gemini" and self.gemini_api_key:
            return "gemini"
        if self.ai_provider == "openai" and self.openai_api_key:
            return "openai"
        if self.ai_provider == "local":
            return "local"
        if self.ai_provider == "auto":
            if self.gemini_api_key:
                return "gemini"
            if self.openai_api_key:
                return "openai"
        return "local"

    @property
    def resolved_model(self) -> str:
        provider = self.resolved_provider
        if provider == "gemini":
            return self.gemini_model
        if provider == "openai":
            return self.openai_model
        return "devlens-ast-heuristic-v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
