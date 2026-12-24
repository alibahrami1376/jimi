from sqlalchemy import Boolean, Column, MetaData, Table, Text
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData(schema="core")

# Only modules that were switched at least once have a row. The rest are enabled.
modules = Table(
    "modules",
    metadata,
    Column("id", Text, primary_key=True),
    Column("enabled", Boolean, nullable=False),
)

settings = Table(
    "settings",
    metadata,
    Column("key", Text, primary_key=True),
    Column("value", JSONB, nullable=False),
)
