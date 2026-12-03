from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CLAIMGUARD_",
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./claimguard.db"
    session_ttl_hours: int = Field(default=12, ge=1, le=168)
    session_cookie_secure: bool = False
    groq_api_key: str | None = None
    gemini_api_key: str | None = None
    openrouter_api_key: str | None = None
    huggingface_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-20b"
    gemini_model: str = "gemini-3.5-flash-lite"
    openrouter_model: str = "openai/gpt-4.1-mini"
    huggingface_model: str = "openai/gpt-oss-120b"
    ai_claim_text_max_chars: int = Field(default=8000, ge=500, le=20000)
    ai_claim_output_tokens: int = Field(default=400, ge=100, le=1000)
    ai_max_claim_workflow_tokens: int = Field(default=20000, ge=2000, le=50000)
    ai_max_estimated_cost_usd: float = Field(default=0.25, gt=0)
    ai_provider_pricing: str | None = None


settings = Settings()
DATABASE_URL = settings.database_url
