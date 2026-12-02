from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_api_key
from app.models.policy import Policy
from app.schemas.policy import PolicyCreate, PolicyRead

router = APIRouter(
    prefix="/policies",
    tags=["policies"],
    dependencies=[Depends(require_api_key)],
)


@router.post("", response_model=PolicyRead, status_code=status.HTTP_201_CREATED)
def create_policy(payload: PolicyCreate, db: Session = Depends(get_db)) -> Policy:
    policy = Policy(**payload.model_dump())
    db.add(policy)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A policy with this policy_number already exists",
        ) from exc
    db.refresh(policy)
    return policy


@router.get("/{policy_number}", response_model=PolicyRead)
def get_policy(policy_number: str, db: Session = Depends(get_db)) -> Policy:
    policy = db.query(Policy).filter_by(policy_number=policy_number).one_or_none()
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Policy not found",
        )
    return policy


