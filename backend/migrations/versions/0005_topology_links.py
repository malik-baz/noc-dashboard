"""Persist synthetic topology relationships.

Revision ID: 0005_topology_links
Revises: 0004_authentication
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_topology_links"
down_revision = "0004_authentication"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "topology_links",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "source_device_id",
            sa.Integer(),
            sa.ForeignKey("devices.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "target_device_id",
            sa.Integer(),
            sa.ForeignKey("devices.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("link_type", sa.String(12), nullable=False),
        sa.Column("description", sa.String(120), nullable=False),
        sa.CheckConstraint("source_device_id < target_device_id", name="ck_topology_link_order"),
        sa.CheckConstraint(
            "link_type IN ('wan','peer','uplink','security','access','wireless')",
            name="ck_topology_link_type",
        ),
        sa.UniqueConstraint("source_device_id", "target_device_id", name="uq_topology_link_pair"),
    )
    op.create_index("ix_topology_links_source", "topology_links", ["source_device_id"])
    op.create_index("ix_topology_links_target", "topology_links", ["target_device_id"])


def downgrade():
    op.drop_table("topology_links")
