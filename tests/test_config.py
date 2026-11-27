import pytest
from pydantic import ValidationError

from api.config import Settings


def make_settings(**env: str) -> Settings:
    # _env_file=None: ignore any local .env so tests are reproducible.
    return Settings(_env_file=None, **env)


def test_defaults(monkeypatch):
    for var in ("LLM_PROVIDER", "LLM_MODEL", "ANTHROPIC_API_KEY", "EMBEDDING_MODEL"):
        monkeypatch.delenv(var, raising=False)
    settings = make_settings()
    assert settings.llm_provider == "anthropic"
    assert settings.embedding_model == "intfloat/multilingual-e5-base"
    assert settings.embedding_dim == 768
    assert settings.anthropic_api_key is None


def test_reads_environment(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "llama3.1:8b")
    settings = make_settings()
    assert settings.llm_provider == "ollama"
    assert settings.llm_model == "llama3.1:8b"


def test_rejects_unknown_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "not-a-provider")
    with pytest.raises(ValidationError):
        make_settings()


def test_api_key_is_not_printed(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-secret-value")
    settings = make_settings()
    assert "sk-secret-value" not in repr(settings)
    assert "sk-secret-value" not in str(settings.anthropic_api_key)
    assert settings.anthropic_api_key.get_secret_value() == "sk-secret-value"
