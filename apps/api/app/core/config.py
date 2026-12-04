from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=True)

    APP_ENV: Literal["development", "test", "production"] = "development"
    LOG_LEVEL: str = "INFO"
    DATABASE_URL: str = "postgresql+psycopg2://querymind:querymind@localhost:5432/querymind"
    LLM_PROVIDER: Literal["ollama", "groq", "openai"] = "ollama"
    LLM_BASE_URL: str | None = "http://ollama:11434/v1"
    LLM_API_KEY: str = "ollama"
    LLM_MODEL: str = "sqlcoder"
    LLM_FALLBACK_MODEL: str | None = None
    EMBEDDING_PROVIDER: Literal["local"] = "local"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    ENABLE_SCHEMA_RAG: bool = False
    ENABLE_GOLDEN_RECORDS: bool = False
    ENABLE_EXTERNAL_CONNECTIONS: bool = False
    ALLOW_PRIVATE_DATABASE_HOSTS: bool = False
    CONNECTION_ENCRYPTION_KEY: str | None = None
    JWT_SECRET_KEY: str | None = None
    AUTH_SESSION_TTL_SECONDS: int = Field(2592000, ge=300, le=31536000)
    ACCESS_TOKEN_TTL_SECONDS: int = Field(900, ge=60, le=86400)
    REFRESH_TOKEN_TTL_SECONDS: int = Field(604800, ge=300, le=31536000)
    DATABASE_CONNECTION_TIMEOUT_SECONDS: int = Field(5, ge=1, le=30)
    DATABASE_STATEMENT_TIMEOUT_MS: int = Field(10000, ge=100, le=300000)
    DATABASE_MAX_RESULT_ROWS: int = Field(500, ge=1, le=10000)
    DATABASE_MAX_SQL_LENGTH: int = Field(10000, ge=100, le=100000)
    SCHEMA_FULL_CONTEXT_TABLE_LIMIT: int = Field(20, ge=1, le=500)
    SCHEMA_RETRIEVAL_TABLE_LIMIT: int = Field(8, ge=1, le=100)
    QUERY_DRAFT_TTL_SECONDS: int = Field(900, ge=60, le=86400)
    MAX_QUESTION_LENGTH: int = Field(1000, ge=1, le=10000)
    MAX_SQL_LENGTH: int = Field(20000, ge=100, le=100000)
    MAX_QUERY_ROWS: int = Field(100, ge=1, le=10000)
    STATEMENT_TIMEOUT_MS: int = Field(10000, ge=100, le=300000)
    LLM_TIMEOUT_SECONDS: float = Field(30, ge=1, le=300)
    LLM_MAX_TOKENS: int = Field(1024, ge=128, le=8192)
    LLM_MAX_RETRIES: int = Field(2, ge=0, le=2)
    LLM_RETRY_BASE_SECONDS: float = Field(0.5, ge=0, le=30)
    RATE_LIMIT_PER_MINUTE: int = Field(60, ge=1, le=10000)
    BLOCKED_COLUMNS: Annotated[list[str], NoDecode] = ["password_hash", "ssn", "secret_key"]
    DATABASE_CONNECT_TIMEOUT_SECONDS: int = Field(5, ge=1, le=30)
    QUERY_MAX_ATTEMPTS: int = Field(3, ge=1, le=5)
    GOLDEN_RECORD_SIMILARITY_THRESHOLD: float = Field(0.70, ge=0, le=1)
    DEFAULT_CONNECTION_KEY: str = "demo_ecom_db"
    CORS_ALLOW_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:4028",
        "http://127.0.0.1:4028",
    ]

    @field_validator("CORS_ALLOW_ORIGINS", mode="before")
    @classmethod
    def parse_origins(cls, value):
        if isinstance(value, str) and not value.lstrip().startswith("["):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
