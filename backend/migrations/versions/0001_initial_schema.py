"""Create initial claim, policy, and audit tables.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "policies",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("policy_number", sa.String(length=64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("coverage_limit", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_until", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_policies_policy_number", "policies", ["policy_number"], unique=True)

    op.create_table(
        "claims",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("external_claim_id", sa.String(length=100), nullable=True),
        sa.Column("policy_id", sa.Integer(), nullable=True),
        sa.Column("claimant_name", sa.String(length=200), nullable=True),
        sa.Column("incident_date", sa.Date(), nullable=True),
        sa.Column("claimed_amount", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("injury_or_damage_type", sa.String(length=500), nullable=True),
        sa.Column("missing_info_flags", sa.JSON(), nullable=False),
        sa.Column("contradiction_flags", sa.JSON(), nullable=False),
        sa.Column("review_reasons", sa.JSON(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("PENDING_REVIEW", name="claimstatus", native_enum=False),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["policy_id"], ["policies.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_claims_external_claim_id", "claims", ["external_claim_id"], unique=True)
    op.create_index("ix_claims_policy_id", "claims", ["policy_id"], unique=False)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("claim_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=True),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Numeric(precision=12, scale=6), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_claim_id", "audit_logs", ["claim_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_logs_claim_id", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("ix_claims_policy_id", table_name="claims")
    op.drop_index("ix_claims_external_claim_id", table_name="claims")
    op.drop_table("claims")
    op.drop_index("ix_policies_policy_number", table_name="policies")
    op.drop_table("policies")
