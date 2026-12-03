from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.insurance import InsuranceType
from app.schemas.recommendation import TokenUsageSummary

ProviderName = Literal["groq", "gemini", "openrouter", "huggingface"]


class ClaimAssistanceRequest(BaseModel):
    source_text: str = Field(min_length=20, max_length=20000)
    insurance_type: InsuranceType
    ai_consent: bool
    provider: ProviderName
    verification_provider: ProviderName

    @model_validator(mode="after")
    def validate_request(self) -> "ClaimAssistanceRequest":
        if not self.ai_consent:
            raise ValueError("Separate consent is required to send claim text to AI")
        if self.provider == self.verification_provider:
            raise ValueError("The verification provider must differ from the primary provider")
        return self


class ClaimDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_date: date | None
    claimed_amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    injury_or_damage_type: str | None = Field(default=None, max_length=500)


class ClaimVerification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agreed: bool
    conflicting_fields: list[str] = Field(default_factory=list, max_length=10)
    notes: str = Field(max_length=400)


class ClaimAssistanceResponse(BaseModel):
    status: Literal[
        "verified_for_user_review",
        "needs_human_review",
        "not_configured",
        "error",
        "insufficient_tokens",
    ]
    workflow_id: str
    insurance_type: InsuranceType
    draft: ClaimDraft | None = None
    verification: ClaimVerification | None = None
    provider: str | None = None
    model: str | None = None
    verification_provider: str | None = None
    verification_model: str | None = None
    attempts: int = 0
    redacted_identifiers: int = 0
    tokens_used_this_request: int = 0
    token_usage_is_estimated: bool = False
    estimated_cost_usd: Decimal | None = None
    token_usage: TokenUsageSummary | None = None
    message: str
    disclaimer: str


class ClaimAssistanceAuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    workflow_id: str
    stage: str
    attempt: int
    provider: str | None
    model: str | None
    status: str
    schema_valid: bool | None
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost_usd: Decimal | None
    details: dict
    created_at: datetime
