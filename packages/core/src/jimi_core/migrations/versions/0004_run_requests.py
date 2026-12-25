"""What each model call asked for, without its text."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("runs", sa.Column("request", JSONB(none_as_null=True)), schema="core")


def downgrade() -> None:
    op.drop_column("runs", "request", schema="core")
