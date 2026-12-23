"""Persist operator-controlled demo mode across simulator restarts."""

import sqlalchemy as sa
from alembic import op

revision = "0006_demo_mode"
down_revision = "0005_topology_links"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "simulator_state",
        sa.Column("demo_mode", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade():
    op.drop_column("simulator_state", "demo_mode")
