"""add notification rules and durable evaluations

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-11-24 09:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b8c9d0e1f2a3"
down_revision: str | None = "a7b8c9d0e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notification_rules",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("case_id", sa.String(length=32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column(
            "trigger_type",
            sa.String(length=30),
            nullable=False,
            server_default="qualys_import_confirmed",
        ),
        sa.Column("conditions_json", sa.Text(), nullable=False),
        sa.Column("content_policy_json", sa.Text(), nullable=False),
        sa.Column(
            "synthesis_policy", sa.String(length=20), nullable=False, server_default="factual_only"
        ),
        sa.Column("author_declared", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.String(length=40), nullable=False),
        sa.Column("activated_at", sa.String(length=40), nullable=True),
        sa.Column("deactivated_at", sa.String(length=40), nullable=True),
        sa.Column("supersedes_rule_id", sa.String(length=32), nullable=True),
        sa.CheckConstraint(
            "status IN ('draft','active','disabled','superseded')", name="rule_status_valid"
        ),
        sa.CheckConstraint(
            "trigger_type IN ('qualys_import_confirmed')", name="rule_trigger_valid"
        ),
        sa.CheckConstraint(
            "synthesis_policy IN ('factual_only','ai_if_budget')",
            name="rule_synthesis_policy_valid",
        ),
        sa.CheckConstraint("version >= 1", name="rule_version_positive"),
        sa.CheckConstraint(
            "status != 'active' OR (activated_at IS NOT NULL AND author_declared != '')",
            name="active_rule_has_author",
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["supersedes_rule_id"], ["notification_rules.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id", "version", name="uq_notification_rules_case_version"),
    )
    op.create_index(
        "ix_notification_rules_case_status",
        "notification_rules",
        ["case_id", "status"],
    )
    op.create_table(
        "notification_rule_contacts",
        sa.Column("rule_id", sa.String(length=32), nullable=False),
        sa.Column("contact_id", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(["rule_id"], ["notification_rules.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["contact_id"], ["contact_channels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("rule_id", "contact_id"),
    )
    op.create_table(
        "notification_rule_evaluations",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("case_id", sa.String(length=32), nullable=False),
        sa.Column("import_id", sa.String(length=32), nullable=False),
        sa.Column("rule_id", sa.String(length=32), nullable=False),
        sa.Column("generation_key", sa.String(length=64), nullable=False),
        sa.Column("report_version_id", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("reason_code", sa.String(length=60), nullable=True),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("created_at", sa.String(length=40), nullable=False),
        sa.Column("claimed_at", sa.String(length=40), nullable=True),
        sa.Column("finished_at", sa.String(length=40), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending','claimed','done','skipped','failed')",
            name="evaluation_status_valid",
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["import_id"], ["qualys_imports.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rule_id"], ["notification_rules.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["report_version_id"], ["report_versions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("generation_key", name="uq_rule_evaluations_generation_key"),
        sa.UniqueConstraint("rule_id", "import_id", name="uq_rule_evaluations_rule_import"),
    )
    op.create_index(
        "ix_rule_evaluations_status",
        "notification_rule_evaluations",
        ["status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_rule_evaluations_status", table_name="notification_rule_evaluations")
    op.drop_table("notification_rule_evaluations")
    op.drop_table("notification_rule_contacts")
    op.drop_index("ix_notification_rules_case_status", table_name="notification_rules")
    op.drop_table("notification_rules")
