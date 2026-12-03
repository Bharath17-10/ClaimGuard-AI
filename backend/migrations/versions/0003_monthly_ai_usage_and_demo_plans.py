"""Track monthly AI token usage and demo plan tiers.

Revision ID: 0003_monthly_ai_usage
Revises: 0002_user_accounts
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_monthly_ai_usage"
down_revision = "0002_user_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "plan_tier",
            sa.String(length=20),
            server_default="free",
            nullable=False,
        ),
    )
    op.create_table(
        "monthly_ai_usage",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("usage_month", sa.String(length=7), nullable=False),
        sa.Column("tokens_used", sa.Integer(), nullable=False),
        sa.Column("tokens_reserved", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_monthly_ai_usage_user_id",
        "monthly_ai_usage",
        ["user_id"],
    )
    op.create_index(
        "uq_monthly_ai_usage_user_month",
        "monthly_ai_usage",
        ["user_id", "usage_month"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_monthly_ai_usage_user_month",
        table_name="monthly_ai_usage",
    )
    op.drop_index("ix_monthly_ai_usage_user_id", table_name="monthly_ai_usage")
    op.drop_table("monthly_ai_usage")
    op.drop_column("users", "plan_tier")
