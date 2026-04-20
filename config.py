"""
Configuration module for Voice AI Agent.
Handles environment variables, database connections, and system settings.
"""

import os
from typing import Optional
from pydantic_settings import BaseSettings
from functools import lru_cache
import logging

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    Provides type-safe configuration with defaults.
    """

    # Server
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000
    ENVIRONMENT: str = "development"

    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/voice_agent_db"
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_TTL: int = 3600
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10

    # AI & LLM
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4-turbo-preview"
    GOOGLE_CLOUD_CREDENTIALS_PATH: Optional[str] = None

    # Speech Services
    STT_SERVICE: str = "google"  # google or whisper
    TTS_SERVICE: str = "google"  # google or elevenlabs
    STT_TIMEOUT: int = 30
    TTS_TIMEOUT: int = 30

    # Agent
    AGENT_REASONING_TIMEOUT: int = 5
    AGENT_MAX_TOOL_CALLS: int = 10
    ENABLE_TOOL_LOGGING: bool = True

    # Memory
    SESSION_MEMORY_TTL: int = 1800  # 30 minutes
    PERSISTENT_MEMORY_RETENTION: int = 2592000  # 30 days
    ENABLE_CONTEXT_COMPRESSION: bool = True

    # Latency Targets (ms)
    STT_LATENCY_TARGET: int = 100
    AGENT_LATENCY_TARGET: int = 200
    TTS_LATENCY_TARGET: int = 100
    END_TO_END_LATENCY_TARGET: int = 450

    # Logging
    LOG_LEVEL: str = "INFO"
    ENABLE_LATENCY_LOGGING: bool = True
    ENABLE_TRACE_LOGGING: bool = False
    LOG_FILE_PATH: str = "/var/log/voice-agent"

    # Security
    API_KEY_REQUIRED: bool = True
    ALLOWED_ORIGINS: list = ["http://localhost:3000"]
    RATE_LIMIT_PER_MINUTE: int = 60

    # Features
    ENABLE_OUTBOUND_CAMPAIGNS: bool = True
    ENABLE_INTERRUPT_HANDLING: bool = True
    ENABLE_MEMORY_OPTIMIZATION: bool = True
    ENABLE_HORIZONTAL_SCALING: bool = False

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    Uses caching to avoid re-reading environment on each call.
    """
    return Settings()


# Validate critical settings
def validate_settings():
    """Validate that all required settings are properly configured."""
    settings = get_settings()

    if not settings.OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY must be set in environment variables")

    if settings.ENVIRONMENT not in ["development", "production"]:
        raise ValueError(f"Invalid ENVIRONMENT: {settings.ENVIRONMENT}")

    logger.info(f"Configuration loaded for {settings.ENVIRONMENT} environment")
    logger.info(f"Target latency: {settings.END_TO_END_LATENCY_TARGET}ms")
    logger.info(f"Redis TTL: {settings.REDIS_TTL}s")


if __name__ == "__main__":
    settings = get_settings()
    print(settings.model_dump())
