import asyncio
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL

from jimi_core.config import Settings
from jimi_core.database import create_engine
from jimi_core.gateway import ModelService
from jimi_core.modules import InstalledModule, load_modules

logger = logging.getLogger(__name__)


def upgrade(url: URL, *, schema: str = "core", versions: Path | None = None) -> None:
    """Bring one schema up to date. ``versions`` defaults to the core's own revisions."""
    config = Config()
    config.set_main_option("script_location", "jimi_core:migrations")
    if versions:
        config.set_main_option("path_separator", "newline")
        config.set_main_option("version_locations", str(versions).replace("%", "%%"))
    config.attributes.update(url=url, schema=schema)
    command.upgrade(config, "head")


def _installed_modules(settings: Settings) -> list[InstalledModule]:
    engine = create_engine(settings.sqlalchemy_url)  # never connects: registering does no I/O
    try:
        return load_modules(engine, ModelService(engine, settings))
    finally:
        asyncio.run(engine.dispose())


def migrate_all(settings: Settings) -> list[str]:
    """Migrate the core, then every module, disabled ones included.

    One module's failure does not stop the others. Returns the ids that failed.
    """
    url = settings.sqlalchemy_url
    upgrade(url)
    failed: list[str] = []
    for module in _installed_modules(settings):
        if module.error:
            failed.append(module.id)
        elif module.migrations:
            try:
                upgrade(url, schema=module.id, versions=module.migrations)
            except Exception:
                logger.exception("Migrating module %s failed", module.id)
                failed.append(module.id)
    return failed
