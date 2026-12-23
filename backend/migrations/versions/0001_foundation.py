"""Enable pgvector and initialize the synthetic platform."""

import sqlalchemy as sa
from alembic import op

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    table = op.create_table(
        "platform_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("data_source", sa.String(20), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("id = 1", name="ck_platform_singleton"),
        sa.CheckConstraint("data_source = 'synthetic'", name="ck_platform_synthetic"),
    )
    op.bulk_insert(table, [{"id": 1, "name": "NOC Demo", "data_source": "synthetic"}])


def downgrade() -> None:
    op.drop_table("platform_state")
    # Preserve the extension: other future tables may depend on its types.
