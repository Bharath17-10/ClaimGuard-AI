"""Assign clearly marked sample insurers to policies without an insurer.

Revision ID: 0005_sample_policy_insurers
Revises: 0004_policy_insurer_name
"""
import random

from alembic import op
import sqlalchemy as sa

revision = "0005_sample_policy_insurers"
down_revision = "0004_policy_insurer_name"
branch_labels = None
depends_on = None


SAMPLE_INSURERS = {
    "health": (
        "HDFC ERGO General Insurance",
        "Tata AIG General Insurance",
        "Star Health & Allied Insurance",
    ),
    "bike": (
        "HDFC ERGO General Insurance",
        "Tata AIG General Insurance",
    ),
    "car": (
        "HDFC ERGO General Insurance",
        "Tata AIG General Insurance",
    ),
    "home": (
        "HDFC ERGO General Insurance",
        "Tata AIG General Insurance",
    ),
    "life": (
        "HDFC Life Insurance",
        "Life Insurance Corporation of India",
    ),
    "travel": (
        "HDFC ERGO General Insurance",
        "Tata AIG General Insurance",
    ),
    "shop": ("Tata AIG General Insurance",),
    "family": (
        "HDFC ERGO General Insurance",
        "Tata AIG General Insurance",
        "Star Health & Allied Insurance",
    ),
    "other": ("Other Sample Insurer", "Example Assurance"),
}


def upgrade() -> None:
    policies = sa.table(
        "policies",
        sa.column("id", sa.Integer),
        sa.column("insurance_type", sa.String(length=20)),
        sa.column("insurer_name", sa.String(length=150)),
    )
    connection = op.get_bind()
    rows = connection.execute(
        sa.select(policies.c.id, policies.c.insurance_type).where(
            policies.c.insurer_name.is_(None)
        )
    )
    for policy_id, insurance_type in rows:
        choices = SAMPLE_INSURERS.get(insurance_type, SAMPLE_INSURERS["other"])
        sample_name = f"Sample: {random.choice(choices)}"
        connection.execute(
            policies.update()
            .where(policies.c.id == policy_id)
            .values(insurer_name=sample_name)
        )


def downgrade() -> None:
    policies = sa.table(
        "policies",
        sa.column("insurer_name", sa.String(length=150)),
    )
    op.get_bind().execute(
        policies.update()
        .where(policies.c.insurer_name.like("Sample: %"))
        .values(insurer_name=None)
    )
