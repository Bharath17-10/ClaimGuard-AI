"""Persist safe per-stage AI workflow metadata.

Revision ID: 0006_ai_workflow_audits
Revises: 0005_sample_policy_insurers
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_ai_workflow_audits"
down_revision = "0005_sample_policy_insurers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_workflow_audits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(length=40), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=True),
        sa.Column("model", sa.String(length=160), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("schema_valid", sa.Boolean(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Numeric(12, 8), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ai_workflow_audits_user_created",
        "ai_workflow_audits",
        ["user_id", "created_at"],
    )
    op.create_index(
        "ix_ai_workflow_audits_workflow_id",
        "ai_workflow_audits",
        ["workflow_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ai_workflow_audits_workflow_id", table_name="ai_workflow_audits")
    op.drop_index("ix_ai_workflow_audits_user_created", table_name="ai_workflow_audits")
    op.drop_table("ai_workflow_audits")
