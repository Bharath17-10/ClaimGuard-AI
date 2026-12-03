from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    Date,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Index,
    JSON,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ClaimStatus(str, Enum):
    PENDING_REVIEW = "PENDING_REVIEW"
    COMPLETED = "COMPLETED"


class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = (
        Index(
            "uq_claims_user_external_claim_id",
            "user_id",
            "external_claim_id",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    external_claim_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=True
    )
    policy_id: Mapped[int | None] = mapped_column(
        ForeignKey("policies.id"), index=True, nullable=True
    )
    insurance_type: Mapped[str] = mapped_column(
        String(20), default="other", nullable=False
    )
    claimant_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    incident_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    claimed_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    injury_or_damage_type: Mapped[str | None] = mapped_column(String(500), nullable=True)
    missing_info_flags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    contradiction_flags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    review_reasons: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[ClaimStatus] = mapped_column(
        SqlEnum(ClaimStatus, native_enum=False),
        default=ClaimStatus.PENDING_REVIEW,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    policy: Mapped["Policy | None"] = relationship(back_populates="claims")
    user: Mapped["User | None"] = relationship(back_populates="claims")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="claim")

    @property
    def policy_insurer_name(self) -> str | None:
        return self.policy.insurer_name if self.policy is not None else None
