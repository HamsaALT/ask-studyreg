"""Application settings, loaded from environment variables and the .env file."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration in one place. Field names map to UPPER_CASE env vars."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql://studyreg:studyreg@localhost:5433/studyreg"

    # LLM (used from milestone 3)
    llm_provider: Literal["anthropic", "ollama"] = "anthropic"
    llm_model: str = "claude-opus-5-5"
    anthropic_api_key: SecretStr | None = None
    ollama_base_url: str = "http://localhost:11434"

    # Embeddings (used from milestone 2)
    embedding_model: str = "intfloat/multilingual-e5-base"
    embedding_dim: int = 768

    # Chunking (tuned in milestone 6). e5 reads at most 512 tokens; 300 words fits safely.
    chunk_max_words: int = 300
    chunk_overlap_words: int = 50


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (read the environment once per process)."""
    return Settings()
