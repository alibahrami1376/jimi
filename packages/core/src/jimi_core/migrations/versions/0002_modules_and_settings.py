"""Module states and app settings."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "modules",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("enabled", sa.Boolean, nullable=False),
        schema="core",
    )
    op.create_table(
        "settings",
        sa.Column("key", sa.Text, primary_key=True),
        sa.Column("value", JSONB, nullable=False),
        schema="core",
    )


def downgrade() -> None:
    op.drop_table("settings", schema="core")
    op.drop_table("modules", schema="core")
