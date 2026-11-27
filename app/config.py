import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="allow")
    APP_NAME: str = "Clinical Multi-Agent Discharge System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # Database configuration - PostgreSQL with automatic SQLite fallback
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql+psycopg2://postgres:postgres@localhost:5432/discharge_db"
    )
    SQLITE_FALLBACK_URL: str = "sqlite:///./clinical_discharge.db"
    
    # Agent & RAG configuration
    RAG_TOP_K: int = 3
    SIMILARITY_THRESHOLD: float = 0.35
    
    # Safety Checkpoint thresholds
    MAX_ALLOWABLE_CRITICAL_INTERACTIONS: int = 0
    REQUIRE_DOCTOR_SIGN_OFF: bool = True
    
    # Server configuration
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # LLM / Groq Configuration (Loaded strictly from environment)
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")

    # Security and Authentication
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "clinical-discharge-workflow-jwt-secret-key-2026-secure")
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # Observability
    OTEL_SERVICE_NAME: str = "clinical-discharge-agent-workflow"
    OTEL_EXPORTER_OTLP_ENDPOINT: Optional[str] = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", None)

settings = Settings()
