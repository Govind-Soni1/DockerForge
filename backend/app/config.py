"""
DockerForge — Application Configuration
Loads settings from environment variables with sensible defaults.
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # --- OpenAI ---
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"

    # --- Retry ---
    MAX_RETRIES: int = 3

    # --- Repository Limits ---
    MAX_REPO_SIZE_MB: int = 500
    MAX_FILE_COUNT: int = 5000
    CLONE_TIMEOUT: int = 120  # seconds

    # --- Docker Limits ---
    MAX_BUILD_TIME: int = 300  # seconds
    MAX_CONTAINER_RUNTIME: int = 30  # seconds
    DOCKER_MEMORY_LIMIT: str = "2g"
    DOCKER_CPU_LIMIT: float = 2.0
    MAX_BUILD_CONTEXT_SIZE_MB: int = 1000

    # --- Cleanup ---
    CLEANUP_ON_COMPLETE: bool = True

    # --- Paths ---
    CLONE_BASE_DIR: str = "/tmp/dockerforge_repos"
    BUILD_BASE_DIR: str = "/tmp/dockerforge_builds"

    # --- CORS ---
    FRONTEND_URL: str = "http://localhost:3000"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


@lru_cache()
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
