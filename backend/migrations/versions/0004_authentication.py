"""Development users and revocable sessions.

Revision ID: 0004_authentication
Revises: 0003_reporting_history
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_authentication"
down_revision = "0003_reporting_history"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("alarms", sa.Column("resolution_source", sa.String(12), nullable=True))
    op.create_check_constraint(
        "ck_alarm_resolution_source",
        "alarms",
        "resolution_source IN ('recovery','operator') OR resolution_source IS NULL",
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(80), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(12), nullable=False),
        sa.CheckConstraint("role IN ('admin','readonly')", name="ck_user_role"),
    )
    op.create_table(
        "user_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_expires_at", "user_sessions", ["expires_at"])


def downgrade():
    op.drop_constraint("ck_alarm_resolution_source", "alarms", type_="check")
    op.drop_column("alarms", "resolution_source")
    op.drop_table("user_sessions")
    op.drop_table("users")
