from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.insurance import InsuranceType

InsurerName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=150),
]


class PolicyCreate(BaseModel):
    policy_number: str = Field(min_length=1, max_length=64)
    insurance_type: InsuranceType = InsuranceType.OTHER
    insurer_name: InsurerName
    active: bool = True
    coverage_limit: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    valid_from: date
    valid_until: date

    @model_validator(mode="after")
    def validate_policy_period(self) -> "PolicyCreate":
        if self.valid_until < self.valid_from:
            raise ValueError("valid_until must be on or after valid_from")
        return self


class PolicyInsurerUpdate(BaseModel):
    insurer_name: InsurerName


class PolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    policy_number: str
    insurance_type: InsuranceType
    insurer_name: str | None
    active: bool
    coverage_limit: Decimal
    valid_from: date
    valid_until: date
