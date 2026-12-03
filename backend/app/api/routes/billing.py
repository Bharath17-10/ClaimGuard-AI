from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.billing import PlanUpgradeRequest

router = APIRouter(prefix="/billing", tags=["billing"])


@router.post("/demo-upgrade", include_in_schema=False)
@router.post("/upgrade")
def require_payment(
    payload: PlanUpgradeRequest,
    current_user: User = Depends(get_current_user),
) -> None:
    raise HTTPException(
        status_code=status.HTTP_402_PAYMENT_REQUIRED,
        detail=(
            f"Payment is required for the {payload.plan_tier.title()} plan. "
            "Secure checkout is not configured, so the plan and token allowance "
            "were not changed."
        ),
    )
