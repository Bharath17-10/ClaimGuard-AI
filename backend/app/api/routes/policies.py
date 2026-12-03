from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.policy import Policy
from app.models.user import User
from app.schemas.policy import PolicyCreate, PolicyInsurerUpdate, PolicyRead

router = APIRouter(prefix="/policies", tags=["policies"])


@router.post("", response_model=PolicyRead, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: PolicyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Policy:
    policy_data = payload.model_dump()
    policy_data["insurance_type"] = payload.insurance_type.value
    policy_data["user_id"] = current_user.id
    policy = Policy(**policy_data)
    db.add(policy)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This policy number is already in your account",
        ) from exc
    db.refresh(policy)
    return policy


@router.get("", response_model=list[PolicyRead])
def list_policies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Policy]:
    return (
        db.query(Policy)
        .filter_by(user_id=current_user.id)
        .order_by(Policy.id.desc())
        .all()
    )


@router.get("/{policy_number}", response_model=PolicyRead)
def get_policy(
    policy_number: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Policy:
    policy = (
        db.query(Policy)
        .filter_by(policy_number=policy_number, user_id=current_user.id)
        .one_or_none()
    )
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Policy not found",
        )
    return policy


@router.patch("/{policy_number}/insurer", response_model=PolicyRead)
def update_policy_insurer(
    policy_number: str,
    payload: PolicyInsurerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Policy:
    policy = (
        db.query(Policy)
        .filter_by(policy_number=policy_number, user_id=current_user.id)
        .one_or_none()
    )
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Policy not found",
        )
    policy.insurer_name = payload.insurer_name
    db.commit()
    db.refresh(policy)
    return policy


