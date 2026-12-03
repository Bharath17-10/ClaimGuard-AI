"""Add claimant accounts, sessions, and ownership to policies and claims.

Revision ID: 0002_user_accounts
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_user_accounts"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("password_hash", sa.String(length=256), nullable=False),
        sa.Column("phone_number", sa.String(length=24), nullable=True),
        sa.Column("age_band", sa.String(length=20), nullable=True),
        sa.Column("region", sa.String(length=100), nullable=True),
        sa.Column("family_size", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index(
        "ix_user_sessions_token_hash",
        "user_sessions",
        ["token_hash"],
        unique=True,
    )

    with op.batch_alter_table("policies", recreate="always") as batch_op:
        batch_op.drop_index("ix_policies_policy_number")
        batch_op.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "insurance_type",
                sa.String(length=20),
                server_default="other",
                nullable=False,
            )
        )
        batch_op.create_foreign_key(
            "fk_policies_user_id_users",
            "users",
            ["user_id"],
            ["id"],
        )
        batch_op.create_index("ix_policies_user_id", ["user_id"])
        batch_op.create_index(
            "uq_policies_user_policy_number",
            ["user_id", "policy_number"],
            unique=True,
        )

    with op.batch_alter_table("claims", recreate="always") as batch_op:
        batch_op.drop_index("ix_claims_external_claim_id")
        batch_op.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "insurance_type",
                sa.String(length=20),
                server_default="other",
                nullable=False,
            )
        )
        batch_op.create_foreign_key(
            "fk_claims_user_id_users",
            "users",
            ["user_id"],
            ["id"],
        )
        batch_op.create_index("ix_claims_user_id", ["user_id"])
        batch_op.create_index(
            "uq_claims_user_external_claim_id",
            ["user_id", "external_claim_id"],
            unique=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("claims", recreate="always") as batch_op:
        batch_op.drop_index("uq_claims_user_external_claim_id")
        batch_op.drop_index("ix_claims_user_id")
        batch_op.drop_constraint("fk_claims_user_id_users", type_="foreignkey")
        batch_op.drop_column("insurance_type")
        batch_op.drop_column("user_id")
        batch_op.create_index(
            "ix_claims_external_claim_id",
            ["external_claim_id"],
            unique=True,
        )

    with op.batch_alter_table("policies", recreate="always") as batch_op:
        batch_op.drop_index("uq_policies_user_policy_number")
        batch_op.drop_index("ix_policies_user_id")
        batch_op.drop_constraint("fk_policies_user_id_users", type_="foreignkey")
        batch_op.drop_column("insurance_type")
        batch_op.drop_column("user_id")
        batch_op.create_index(
            "ix_policies_policy_number",
            ["policy_number"],
            unique=True,
        )

    op.drop_index("ix_user_sessions_token_hash", table_name="user_sessions")
    op.drop_index("ix_user_sessions_user_id", table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
