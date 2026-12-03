from typing import Literal

from pydantic import BaseModel


class PlanUpgradeRequest(BaseModel):
    plan_tier: Literal["plus", "pro"]
