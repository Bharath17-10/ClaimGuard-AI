from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.policy import Policy
from app.models.user import User
from app.schemas.recommendation import (
    RecommendationRequest,
    RecommendationResponse,
    TokenUsageSummary,
)
from app.services.recommendations import DISCLAIMER, generate_insurance_suggestions
from app.services.token_usage import (
    current_usage_month,
    get_usage_summary,
    reserve_monthly_tokens,
    settle_monthly_tokens,
)

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("/usage", response_model=TokenUsageSummary)
def get_recommendation_usage(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TokenUsageSummary:
    return get_usage_summary(db, current_user)


@router.post("", response_model=RecommendationResponse)
async def get_recommendations(
    payload: RecommendationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RecommendationResponse:
    usage_month = current_usage_month()
    initial_usage = get_usage_summary(db, current_user, usage_month)
    if not reserve_monthly_tokens(
        db,
        current_user.plan_tier,
        current_user.id,
        usage_month,
    ):
        message = (
            f"You've used all {initial_usage.token_limit:,} AI tokens for this "
            f"month. Your quota resets on {initial_usage.resets_at:%B %d}."
            if initial_usage.remaining_tokens == 0
            else (
                "There aren't enough tokens left for another AI request this "
                f"month. Your quota resets on {initial_usage.resets_at:%B %d}."
            )
        )
        return RecommendationResponse(
            status=(
                "quota_exceeded"
                if initial_usage.remaining_tokens == 0
                else "insufficient_tokens"
            ),
            message=message,
            disclaimer=DISCLAIMER,
            token_usage=initial_usage,
        )

    existing_types = sorted(
        {
            policy.insurance_type
            for policy in db.query(Policy)
            .filter_by(user_id=current_user.id)
            .all()
        }
    )
    recommendation: RecommendationResponse | None = None
    try:
        recommendation = await generate_insurance_suggestions(
            payload,
            age_band=current_user.age_band,
            region=current_user.region,
            family_size=current_user.family_size,
            existing_types=existing_types,
        )
    finally:
        settle_monthly_tokens(
            db,
            current_user.id,
            usage_month,
            (
                recommendation.tokens_used_this_request
                if recommendation and recommendation.tokens_used_this_request is not None
                else 0
            ),
        )

    if recommendation is None:
        raise RuntimeError("Recommendation request completed without a response")

    return recommendation.model_copy(
        update={
            "token_usage": get_usage_summary(db, current_user, usage_month),
        }
    )
