"""Settings of each conversation, and the ones that a new conversation starts with."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision: str = "0003"
down_revision: str | None = "0002"


def upgrade() -> None:
    op.add_column(
        "conversations", sa.Column("settings", JSONB, server_default="{}", nullable=False)
    )
    op.create_table(
        "settings",
        sa.Column("key", sa.Text, primary_key=True),
        sa.Column("value", JSONB, nullable=False),
    )
    op.add_column("messages", sa.Column("history_limit", sa.Integer))
    op.add_column("messages", sa.Column("refused_options", ARRAY(sa.Text)))


def downgrade() -> None:
    op.drop_column("messages", "refused_options")
    op.drop_column("messages", "history_limit")
    op.drop_table("settings")
    op.drop_column("conversations", "settings")
