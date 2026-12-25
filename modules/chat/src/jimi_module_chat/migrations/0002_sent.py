"""Which messages went out to get each reply."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision: str = "0002"
down_revision: str | None = "0001"


def upgrade() -> None:
    op.add_column("messages", sa.Column("sent_ids", ARRAY(sa.BigInteger)))
    op.add_column("messages", sa.Column("system_prompt", sa.Text))


def downgrade() -> None:
    op.drop_column("messages", "system_prompt")
    op.drop_column("messages", "sent_ids")
