# config management using pydantic-settings

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    #postgres
    POSTGRES_USER: str = "user"
    POSTGRES_PASSWORD: str = "password"
    POSTGRES_DB: str = "prompt_db"
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    
    # temporal
    TEMPORAL_HOST: str = "localhost"
    TEMPORAL_PORT: int = 7233
    TEMPORAL_NAMESPACE: str = "default"
    TEMPORAL_TASK_QUEUE: str = "prompt-processing-queue"
    
    #ratelimiting (300 per min = 5 per sec)
    LLM_RATE_LIMIT_PER_SECOND: float = 5.0
    
    # api
    API_TIMEOUT_SECONDS: int = 30
    
    #semantic cache
    CACHE_SIMILARITY_THRESHOLD: float = 0.9
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    
    @property
    def DB_URL(self) -> str:
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.POSTGRES_DB}"
        )
    
    @property
    def TEMPORAL_ADDRESS(self) -> str:
        return f"{self.TEMPORAL_HOST}:{self.TEMPORAL_PORT}"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
