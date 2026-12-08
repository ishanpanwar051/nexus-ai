from typing import List, Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import secrets


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # General Project
    PROJECT_NAME: str = "Nexus AI"
    ENVIRONMENT: str = "development"  # development, staging, production
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    # Security & Auth
    SECRET_KEY: str = Field(
        default_factory=lambda: secrets.token_urlsafe(32),
        description="Master secret key for signing JWTs",
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # AES-256-GCM Encryption Key for 3rd-party tokens (must be 32 bytes hex)
    DATA_ENCRYPTION_KEY: str = Field(
        default_factory=lambda: secrets.token_hex(32),
        description="64-character hex string representing a 32-byte key for AES-256-GCM",
    )

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./nexus_ai.db"
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_ENABLED: bool = True

    # Vector Storage (Qdrant)
    QDRANT_URL: Optional[str] = "http://localhost:6333"
    QDRANT_API_KEY: Optional[str] = None
    QDRANT_COLLECTION: str = "nexus_knowledge_vectors"
    USE_IN_MEMORY_VECTOR: bool = True  # True allows embedded in-memory Qdrant for dev/testing without server

    # LLM & Embeddings
    LLM_PROVIDER: str = "openai"  # openai, gemini, or openai_compatible
    LLM_API_KEY: Optional[str] = None
    LLM_BASE_URL: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = "mock-openai-key"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSION: int = 1536
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TEMPERATURE: float = 0.2
    LLM_TIMEOUT_SECONDS: float = 20.0
    RERANKER_PROVIDER: str = "hybrid_lexical"  # hybrid_lexical or llm
    USE_MOCK_LLM: bool = True  # Set False with a real API key to enable live LLM generation

    # Shopify Integration
    SHOPIFY_API_KEY: str = "mock_shopify_api_key"
    SHOPIFY_API_SECRET: str = "mock_shopify_api_secret"
    SHOPIFY_SCOPES: str = "read_products,read_orders,read_fulfillments,read_shipping"
    SHOPIFY_REDIRECT_URI: str = "http://localhost:8000/api/v1/shopify/callback"
    USE_MOCK_SHOPIFY: bool = True  # Highly realistic mock Shopify provider for testing & dev

    # CORS Allowlist
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
    ]

    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 5

    # Telemetry
    ENABLE_TELEMETRY: bool = False
    LOG_LEVEL: str = "INFO"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v):
        if isinstance(v, str):
            val = v.strip()
            if val.startswith("postgres://"):
                return "postgresql+asyncpg://" + val[len("postgres://"):]
            if val.startswith("postgresql://") and "+asyncpg" not in val:
                return "postgresql+asyncpg://" + val[len("postgresql://"):]
        return v

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v):
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        return v


settings = Settings()
