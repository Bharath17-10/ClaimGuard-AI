from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.models.ai_workflow_audit import AIWorkflowAudit
from app.models.audit_log import AuditLog
from app.models.claim import Claim, ClaimStatus
from app.models.policy import Policy
from app.models.user import User
from app.schemas.claim import ClaimCreate, ClaimRead
from app.schemas.claim_assistance import ClaimAssistanceRequest, ClaimAssistanceResponse
from app.schemas.claim_assistance import ClaimAssistanceAuditRead
from app.services.claim_assistance import (
    estimate_workflow_reservation,
    new_workflow_id,
    perform_claim_assistance,
    record_workflow_preflight,
    redact_claim_text,
)
from app.services.claims import build_claim
from app.services.token_usage import (
    current_usage_month,
    get_usage_summary,
    reserve_monthly_tokens,
    settle_monthly_tokens,
)

router = APIRouter(prefix="/claims", tags=["claims"])


@router.get(
    "/ai-workflows/{workflow_id}",
    response_model=list[ClaimAssistanceAuditRead],
)
def get_claim_assistance_audit(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AIWorkflowAudit]:
    records = (
        db.query(AIWorkflowAudit)
        .filter_by(workflow_id=workflow_id, user_id=current_user.id)
        .order_by(AIWorkflowAudit.created_at, AIWorkflowAudit.id)
        .all()
    )
    if not records:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI workflow audit not found",
        )
    return records


@router.post("/assist", response_model=ClaimAssistanceResponse)
async def assist_with_claim_intake(
    payload: ClaimAssistanceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClaimAssistanceResponse:
    if len(payload.source_text) > settings.ai_claim_text_max_chars:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                "Claim text exceeds the configured limit of "
                f"{settings.ai_claim_text_max_chars} characters. Shorten it; "
                "input is never truncated automatically."
            ),
        )

    workflow_id = new_workflow_id()
    redacted_text, redacted_count = redact_claim_text(
        payload.source_text,
        current_user.full_name,
    )
    reservation = estimate_workflow_reservation(redacted_text)
    usage_month = current_usage_month()
    initial_usage = get_usage_summary(db, current_user, usage_month)
    if reservation > settings.ai_max_claim_workflow_tokens:
        record_workflow_preflight(
            db,
            workflow_id=workflow_id,
            user_id=current_user.id,
            status="token_budget_exceeded",
            details={"estimated_reservation_tokens": reservation},
        )
        return ClaimAssistanceResponse(
            status="error",
            workflow_id=workflow_id,
            insurance_type=payload.insurance_type,
            message="This input exceeds the configured per-workflow token budget. Shorten it and try again.",
            disclaimer="AI-assisted drafts are not coverage decisions or claim approvals.",
            token_usage=initial_usage,
        )
    if not reserve_monthly_tokens(
        db,
        current_user.plan_tier,
        current_user.id,
        usage_month,
        reservation_tokens=reservation,
    ):
        record_workflow_preflight(
            db,
            workflow_id=workflow_id,
            user_id=current_user.id,
            status="monthly_quota_exceeded",
            details={"estimated_reservation_tokens": reservation},
        )
        return ClaimAssistanceResponse(
            status="insufficient_tokens",
            workflow_id=workflow_id,
            insurance_type=payload.insurance_type,
            message=(
                "There are not enough monthly tokens to safely reserve this "
                "multi-stage workflow. Shorten the input or try after the quota resets."
            ),
            disclaimer="AI-assisted drafts are not coverage decisions or claim approvals.",
            token_usage=initial_usage,
        )

    result: ClaimAssistanceResponse | None = None
    try:
        result = await perform_claim_assistance(
            payload,
            user=current_user,
            db=db,
            workflow_id=workflow_id,
            redacted_input=redacted_text,
            redacted_identifiers=redacted_count,
        )
    finally:
        settle_monthly_tokens(
            db,
            current_user.id,
            usage_month,
            result.tokens_used_this_request if result is not None else 0,
            reservation_tokens=reservation,
        )

    if result is None:
        raise RuntimeError("Claim assistance completed without a response")
    return result.model_copy(
        update={"token_usage": get_usage_summary(db, current_user, usage_month)}
    )


@router.post("", response_model=ClaimRead, status_code=status.HTTP_201_CREATED)
def create_claim(
    payload: ClaimCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Claim:
    policy = None
    if payload.policy_number:
        policy = (
            db.query(Policy)
            .filter_by(
                policy_number=payload.policy_number,
                user_id=current_user.id,
            )
            .one_or_none()
        )
        if policy is not None and policy.insurance_type != payload.insurance_type.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The selected policy does not match the insurance type",
            )
    claim = build_claim(
        payload,
        policy,
        user_id=current_user.id,
        claimant_name=current_user.full_name,
    )
    try:
        db.add(claim)
        db.flush()
        db.add(
            AuditLog(
                claim_id=claim.id,
                event_type="CLAIM_SUBMITTED",
                details={
                    "status": claim.status.value,
                    "review_reasons": claim.review_reasons,
                    "missing_info_flags": claim.missing_info_flags,
                    "validation_status": "VALID",
                },
            )
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A claim with this external_claim_id already exists",
        ) from exc
    db.refresh(claim)
    return claim


@router.get("", response_model=list[ClaimRead])
def list_claims(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Claim]:
    return (
        db.query(Claim)
        .options(joinedload(Claim.policy))
        .filter_by(user_id=current_user.id)
        .order_by(Claim.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/{claim_id}", response_model=ClaimRead)
def get_claim(
    claim_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Claim:
    claim = (
        db.query(Claim)
        .options(joinedload(Claim.policy))
        .filter_by(id=claim_id, user_id=current_user.id)
        .one_or_none()
    )
    if claim is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Claim not found",
        )
    return claim
