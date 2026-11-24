"""evaluation recovery attempts

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-11-24 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9d0e1f2a3b4"
down_revision: str | None = "b8c9d0e1f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("notification_rule_evaluations") as batch:
        batch.add_column(
            sa.Column(
                "recovery_attempts",
                sa.Integer(),
                nullable=False,
                server_default="0",
            )
        )
        batch.create_check_constraint("evaluation_recovery_nonnegative", "recovery_attempts >= 0")


def downgrade() -> None:
    with op.batch_alter_table("notification_rule_evaluations") as batch:
        batch.drop_constraint("evaluation_recovery_nonnegative", type_="check")
        batch.drop_column("recovery_attempts")
