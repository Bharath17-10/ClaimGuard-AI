from datetime import date, datetime, timedelta, timezone

from sqlalchemy import case, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.monthly_ai_usage import MonthlyAIUsage
from app.models.user import User
from app.schemas.recommendation import TokenUsageSummary

PLAN_TOKEN_LIMITS = {
    "free": 10_000,
    "plus": 25_000,
    "pro": 50_000,
}
TOKEN_RESERVATION_PER_REQUEST = 1_500
INDIA_TIMEZONE = timezone(timedelta(hours=5, minutes=30))


def current_usage_month() -> str:
    return datetime.now(INDIA_TIMEZONE).strftime("%Y-%m")


def token_limit_for_plan(plan_tier: str) -> int:
    return PLAN_TOKEN_LIMITS.get(plan_tier, PLAN_TOKEN_LIMITS["free"])


def _next_month(month: str) -> date:
    year, month_number = (int(part) for part in month.split("-"))
    if month_number == 12:
        return date(year + 1, 1, 1)
    return date(year, month_number + 1, 1)


def get_usage_summary(
    db: Session,
    user: User,
    usage_month: str | None = None,
) -> TokenUsageSummary:
    month = usage_month or current_usage_month()
    usage = (
        db.query(MonthlyAIUsage)
        .filter_by(user_id=user.id, usage_month=month)
        .one_or_none()
    )
    used_tokens = usage.tokens_used if usage else 0
    token_limit = token_limit_for_plan(user.plan_tier)
    return TokenUsageSummary(
        month=month,
        used_tokens=used_tokens,
        token_limit=token_limit,
        remaining_tokens=max(0, token_limit - used_tokens),
        resets_at=_next_month(month),
    )


def reserve_monthly_tokens(
    db: Session,
    plan_tier: str,
    user_id: int,
    usage_month: str,
    reservation_tokens: int = TOKEN_RESERVATION_PER_REQUEST,
) -> bool:
    if reservation_tokens <= 0:
        raise ValueError("Token reservation must be positive")
    usage = (
        db.query(MonthlyAIUsage)
        .filter_by(user_id=user_id, usage_month=usage_month)
        .one_or_none()
    )
    if usage is None:
        db.add(
            MonthlyAIUsage(
                user_id=user_id,
                usage_month=usage_month,
                tokens_used=0,
                tokens_reserved=0,
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()

    updated = db.execute(
        update(MonthlyAIUsage)
        .where(
            MonthlyAIUsage.user_id == user_id,
            MonthlyAIUsage.usage_month == usage_month,
            MonthlyAIUsage.tokens_used
            + MonthlyAIUsage.tokens_reserved
            + reservation_tokens
            <= token_limit_for_plan(plan_tier),
        )
        .values(
            tokens_reserved=(
                MonthlyAIUsage.tokens_reserved + reservation_tokens
            ),
            updated_at=datetime.now(timezone.utc),
        )
    )
    reserved = updated.rowcount == 1
    if reserved:
        db.commit()
    else:
        db.rollback()
    return reserved


def settle_monthly_tokens(
    db: Session,
    user_id: int,
    usage_month: str,
    tokens_to_record: int,
    reservation_tokens: int = TOKEN_RESERVATION_PER_REQUEST,
) -> None:
    updated = db.execute(
        update(MonthlyAIUsage)
        .where(
            MonthlyAIUsage.user_id == user_id,
            MonthlyAIUsage.usage_month == usage_month,
        )
        .values(
            tokens_used=MonthlyAIUsage.tokens_used + max(0, tokens_to_record),
            tokens_reserved=case(
                (
                    MonthlyAIUsage.tokens_reserved >= reservation_tokens,
                    MonthlyAIUsage.tokens_reserved - reservation_tokens,
                ),
                else_=0,
            ),
            updated_at=datetime.now(timezone.utc),
        )
    )
    if updated.rowcount != 1:
        db.rollback()
        raise RuntimeError("Could not record monthly AI token usage")
    db.commit()
