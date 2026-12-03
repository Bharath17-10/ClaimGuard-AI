from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.models.insurance import InsuranceType


class RecommendationRequest(BaseModel):
    insurance_types: list[InsuranceType] = Field(min_length=1, max_length=8)
    ai_consent: bool
    provider: Literal["groq", "gemini", "openrouter", "huggingface"] | None = None

    @model_validator(mode="after")
    def require_consent(self) -> "RecommendationRequest":
        if not self.ai_consent:
            raise ValueError("Consent is required to send profile categories to AI")
        return self


class TokenUsageSummary(BaseModel):
    month: str
    used_tokens: int
    token_limit: int
    remaining_tokens: int
    resets_at: date


class RecommendationResponse(BaseModel):
    status: Literal[
        "success",
        "not_configured",
        "error",
        "quota_exceeded",
        "insufficient_tokens",
    ]
    provider: str | None = None
    model: str | None = None
    suggestions: str | None = None
    message: str | None = None
    disclaimer: str
    token_usage: TokenUsageSummary | None = None
    tokens_used_this_request: int | None = None
    token_usage_is_estimated: bool = False
