from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.claim import ClaimStatus
from app.models.insurance import InsuranceType


class ClaimCreate(BaseModel):
    insurance_type: InsuranceType = InsuranceType.OTHER
    external_claim_id: str | None = Field(default=None, min_length=1, max_length=100)
    policy_number: str | None = Field(default=None, min_length=1, max_length=64)
    incident_date: date | None = None
    claimed_amount: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=2
    )
    injury_or_damage_type: str | None = Field(
        default=None, min_length=1, max_length=500
    )
    missing_info_flags: list[str] = Field(default_factory=list, max_length=50)
    contradiction_flags: list[str] = Field(default_factory=list, max_length=50)


class ClaimRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    external_claim_id: str | None
    insurance_type: InsuranceType
    policy_id: int | None
    policy_insurer_name: str | None
    claimant_name: str | None
    incident_date: date | None
    claimed_amount: Decimal | None
    injury_or_damage_type: str | None
    missing_info_flags: list[str]
    contradiction_flags: list[str]
    review_reasons: list[str]
    status: ClaimStatus
    created_at: datetime
