from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "SupplyMind-RAG API"
    APP_VERSION: str = "1.0.0"
    DATABASE_URL: str = "postgresql+asyncpg://rag_admin:changeme_secure_password@localhost:5432/supplymind_db"
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_COLLECTION: str = "supplymind_chunks"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://groq.com"
    LLM_MODEL: str = "llama-3.3-70b-versatile"


settings = Settings()
