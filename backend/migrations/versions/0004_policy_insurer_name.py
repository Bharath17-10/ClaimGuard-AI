"""Store insurer name on each policy.

Revision ID: 0004_policy_insurer_name
Revises: 0003_monthly_ai_usage
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_policy_insurer_name"
down_revision = "0003_monthly_ai_usage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "policies",
        sa.Column("insurer_name", sa.String(length=150), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("policies", "insurer_name")
