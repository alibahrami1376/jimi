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

    url = load_settings().sqlalchemy_url
    configure_logging(url)
    failed = migrate_all(url)
    if failed:
        sys.exit(f"These modules were not migrated: {', '.join(failed)}. See the errors above.")
    print("The database is up to date.")
