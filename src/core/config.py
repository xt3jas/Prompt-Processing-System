"""
Configuration Management using pydantic-settings.

Provides centralized environment variable management with smart defaults
for both local development and containerized deployment.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    
    Smart Host Logic:
    - DB_HOST defaults to 'localhost' for local development scripts
    - Override to 'postgres' when running inside Docker containers
    """
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    # PostgreSQL Configuration
    POSTGRES_USER: str = "user"
    POSTGRES_PASSWORD: str = "password"
    POSTGRES_DB: str = "prompt_db"
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    
    # Temporal Configuration
    TEMPORAL_HOST: str = "localhost"
    TEMPORAL_PORT: int = 7233
    TEMPORAL_NAMESPACE: str = "default"
    TEMPORAL_TASK_QUEUE: str = "prompt-processing-queue"
    
    # Rate Limiting (300 calls per minute = 5 per second)
    LLM_RATE_LIMIT_PER_SECOND: float = 5.0
    
    # API Configuration
    API_TIMEOUT_SECONDS: int = 30
    
    # Semantic Cache Configuration
    CACHE_SIMILARITY_THRESHOLD: float = 0.9
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    
    @property
    def DB_URL(self) -> str:
        """Construct PostgreSQL connection URL dynamically."""
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.POSTGRES_DB}"
        )
    
    @property
    def TEMPORAL_ADDRESS(self) -> str:
        """Construct Temporal server address."""
        return f"{self.TEMPORAL_HOST}:{self.TEMPORAL_PORT}"


@lru_cache()
def get_settings() -> Settings:
    """
    Cached settings instance.
    
    Uses LRU cache to avoid re-parsing environment variables on every access.
    """
    return Settings()


# Convenience export
settings = get_settings()
