from sqlalchemy import Boolean, Column, DateTime, Index, Integer, MetaData, Table, Text, Uuid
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

module_settings = Table(
    "module_settings",
    metadata,
    Column("module_id", Text, primary_key=True),
    Column("key", Text, primary_key=True),
    Column("value", JSONB, nullable=False),
)

# One row per model call. The text that was sent or received is never stored here.
runs = Table(
    "runs",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("module_id", Text, nullable=False),
    Column("connection", Text, nullable=False),
    Column("model", Text, nullable=False),
    Column("address", Text),
    Column("status", Text, nullable=False),
    Column("error", Text),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("duration_ms", Integer),
    Column("first_chunk_ms", Integer),
    Column("input_tokens", Integer),
    Column("output_tokens", Integer),
    Column("finish_reason", Text),
    Column("request", JSONB(none_as_null=True)),
    Index("ix_runs_module_id_started_at", "module_id", "started_at"),
)
