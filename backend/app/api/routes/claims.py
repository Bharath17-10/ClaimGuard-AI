from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_api_key
from app.models.audit_log import AuditLog
from app.models.claim import Claim
from app.models.policy import Policy
from app.schemas.claim import ClaimCreate, ClaimRead
from app.services.claims import build_claim

router = APIRouter(
    prefix="/claims",
    tags=["claims"],
    dependencies=[Depends(require_api_key)],
)


@router.post("", response_model=ClaimRead, status_code=status.HTTP_201_CREATED)
def create_claim(payload: ClaimCreate, db: Session = Depends(get_db)) -> Claim:
    policy = (
        db.query(Policy)
        .filter_by(policy_number=payload.policy_number)
        .one_or_none()
    )
    claim = build_claim(payload, policy)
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
) -> list[Claim]:
    return (
        db.query(Claim)
        .order_by(Claim.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/{claim_id}", response_model=ClaimRead)
def get_claim(claim_id: int, db: Session = Depends(get_db)) -> Claim:
    claim = db.query(Claim).filter_by(id=claim_id).one_or_none()
    if claim is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Claim not found",
        )
    return claim
