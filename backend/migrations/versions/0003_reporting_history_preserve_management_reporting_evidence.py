"""Preserve management reporting evidence without fabricating pre-upgrade history.

Revision ID: 0003_reporting_history
Revises: 0002_synthetic_network
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_reporting_history"
down_revision = "0002_synthetic_network"
branch_labels = None
depends_on = None


def hourly_columns():
    return [
        sa.Column("hour_start", sa.DateTime(timezone=True), primary_key=True),
        sa.Column(
            "site_id",
            sa.Integer(),
            sa.ForeignKey("sites.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("device_name", sa.String(80), nullable=False),
        sa.Column("site_name", sa.String(80), nullable=False),
        *(
            sa.Column(name, sa.Float(), nullable=False)
            for name in (
                "observed_seconds",
                "up_seconds",
                "down_seconds",
                "degraded_seconds",
                "unknown_seconds",
                "excluded_seconds",
            )
        ),
        sa.Column("metrics", postgresql.JSONB(), nullable=False),
    ]


AUDIT_KEYS = (
    ("incidents", "device_id", "devices"),
    ("alarms", "device_id", "devices"),
    ("alarms", "interface_id", "interfaces"),
    ("events", "device_id", "devices"),
)


def audit_deletion_policy(policy):
    for table, column, parent in AUDIT_KEYS:
        name = f"{table}_{column}_fkey"
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(name, table, parent, [column], ["id"], ondelete=policy)


def upgrade():
    op.create_table(
        "collection_windows",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("last_observed_at >= started_at", name="ck_collection_order"),
    )
    op.create_index(
        "ix_collection_windows_time", "collection_windows", ["started_at", "last_observed_at"]
    )
    for table, column, parent in (
        ("device_hourly", "device_id", "devices"),
        ("interface_hourly", "interface_id", "interfaces"),
    ):
        extra = (
            []
            if table == "device_hourly"
            else [
                sa.Column(
                    "device_id",
                    sa.Integer(),
                    sa.ForeignKey("devices.id", ondelete="RESTRICT"),
                    nullable=False,
                )
            ]
        )
        op.create_table(
            table,
            sa.Column(
                column,
                sa.Integer(),
                sa.ForeignKey(f"{parent}.id", ondelete="RESTRICT"),
                primary_key=True,
            ),
            *extra,
            *hourly_columns(),
            sa.CheckConstraint(
                "observed_seconds >= 0 AND up_seconds >= 0 AND down_seconds >= 0 AND "
                "degraded_seconds >= 0 AND unknown_seconds >= 0 AND excluded_seconds >= 0",
                name=f"ck_{table}_durations",
            ),
        )
        op.create_index(f"ix_{table}_time", table, ["hour_start"])
    op.create_table(
        "incident_affected_devices",
        sa.Column(
            "incident_id",
            sa.Integer(),
            sa.ForeignKey("incidents.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "device_id",
            sa.Integer(),
            sa.ForeignKey("devices.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "site_id", sa.Integer(), sa.ForeignKey("sites.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("device_name", sa.String(80), nullable=False),
        sa.Column("site_name", sa.String(80), nullable=False),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), nullable=False),
    )
    for table in ("events", "alarms"):
        op.add_column(table, sa.Column("site_id", sa.Integer(), nullable=True))
        op.add_column(table, sa.Column("device_name", sa.String(80), nullable=True))
        op.add_column(table, sa.Column("site_name", sa.String(80), nullable=True))
        op.create_foreign_key(
            f"{table}_site_id_fkey", table, "sites", ["site_id"], ["id"], ondelete="RESTRICT"
        )
    op.add_column("events", sa.Column("interface_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "events_interface_id_fkey",
        "events",
        "interfaces",
        ["interface_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    for name, length in (("previous_state", 12), ("current_state", 12), ("admin_state", 8)):
        op.add_column("events", sa.Column(name, sa.String(length), nullable=True))
    op.add_column("incidents", sa.Column("detected_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "incidents", sa.Column("severity", sa.String(12), server_default="info", nullable=False)
    )
    op.create_check_constraint(
        "ck_incident_severity", "incidents", "severity IN ('info','warning','major','critical')"
    )
    for name in ("probable_cause", "impact", "resolution"):
        op.add_column("incidents", sa.Column(name, sa.String(500), nullable=True))
    op.add_column("incidents", sa.Column("follow_up_actions", postgresql.JSONB(), nullable=True))
    # Only timestamps/severity proven by already-correlated alarms are recoverable.
    # Old scope snapshots, coverage, transitions and narratives deliberately remain absent.
    op.execute(
        sa.text("""
        UPDATE incidents i SET detected_at = evidence.detected_at,
            severity = CASE evidence.rank WHEN 3 THEN 'critical' WHEN 2 THEN 'major'
                       WHEN 1 THEN 'warning' ELSE 'info' END
        FROM (
            SELECT a.incident_id, min(a.first_seen) AS detected_at,
                   max(CASE a.severity WHEN 'critical' THEN 3 WHEN 'major' THEN 2
                       WHEN 'warning' THEN 1 ELSE 0 END) AS rank
            FROM alarms a JOIN incidents origin ON origin.id = a.incident_id
            WHERE a.first_seen >= origin.started_at
            GROUP BY a.incident_id
        ) evidence WHERE i.id = evidence.incident_id
    """)
    )
    audit_deletion_policy("RESTRICT")


def downgrade():
    # Explicitly destructive to reporting evidence; ordinary startup only upgrades.
    audit_deletion_policy("CASCADE")
    op.drop_constraint("ck_incident_severity", "incidents", type_="check")
    for name in (
        "detected_at",
        "severity",
        "probable_cause",
        "impact",
        "resolution",
        "follow_up_actions",
    ):
        op.drop_column("incidents", name)
    op.drop_constraint("events_interface_id_fkey", "events", type_="foreignkey")
    for name in ("interface_id", "previous_state", "current_state", "admin_state"):
        op.drop_column("events", name)
    for table in ("events", "alarms"):
        op.drop_constraint(f"{table}_site_id_fkey", table, type_="foreignkey")
        for name in ("site_id", "device_name", "site_name"):
            op.drop_column(table, name)
    op.drop_table("incident_affected_devices")
    for table in ("interface_hourly", "device_hourly"):
        op.drop_index(f"ix_{table}_time", table_name=table)
        op.drop_table(table)
    op.drop_index("ix_collection_windows_time", table_name="collection_windows")
    op.drop_table("collection_windows")
