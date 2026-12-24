import argparse
import sys

from jimi_core.config import load_settings
from jimi_core.logs import configure_logging
from jimi_core.migrate import migrate_all


def main() -> None:
    parser = argparse.ArgumentParser(prog="jimi")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="update the database for the core and every module")
    parser.parse_args()

    settings = load_settings()
    configure_logging(settings.secrets)
    failed = migrate_all(settings)
    if failed:
        sys.exit(f"These modules were not migrated: {', '.join(failed)}. See the errors above.")
    print("The database is up to date.")
