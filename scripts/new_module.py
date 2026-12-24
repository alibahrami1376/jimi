"""Create a module from templates/module.

Usage: uv run python scripts/new_module.py notes "My notes"
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

from jimi_sdk import ModuleManifest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "module"


def create_module(id: str, name: str, modules: Path = ROOT / "modules") -> Path:
    """Write the module's folder. Raises ValueError for a bad id or name."""
    manifest = ModuleManifest(id=id, name=name, version="0.1.0", sdk_version=">=0.1")
    if not manifest.name.isprintable():
        raise ValueError("the name may not contain line breaks or control characters")

    target = modules / manifest.id
    target.mkdir(parents=True)  # fails if it exists, so nothing is ever overwritten
    try:
        for source in TEMPLATE.rglob("*"):
            if source.is_dir() or "__pycache__" in source.parts:
                continue
            text = source.read_text(encoding="utf-8")
            text = text.replace("MODULE_ID", manifest.id)
            # A JSON string is also a valid Python and TOML string.
            text = text.replace('"MODULE_NAME"', json.dumps(manifest.name, ensure_ascii=False))
            text = text.replace("MODULE_NAME", manifest.name)
            relative = source.relative_to(TEMPLATE).as_posix().replace("MODULE_ID", manifest.id)
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(text, encoding="utf-8", newline="\n")
    except BaseException:
        shutil.rmtree(target)  # only what this call has just made
        raise
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a Jimi module.")
    parser.add_argument("id", help="lowercase letters, digits and _, for example notes")
    parser.add_argument("name", help='the name people see, for example "My notes"')
    arguments = parser.parse_args()

    try:
        target = create_module(arguments.id, arguments.name)
    except ValidationError as error:
        problems = "; ".join(f"{e['loc'][0]}: {e['msg']}" for e in error.errors())
        sys.exit(f"Nothing was created. {problems}")
    except ValueError as error:
        sys.exit(f"Nothing was created: {error}.")
    except FileExistsError:
        sys.exit(f"Nothing was created: modules/{arguments.id} already exists.")

    print(f"Created {target.relative_to(ROOT).as_posix()}. Next, stop Jimi if it runs, then:\n")
    print("  corepack pnpm install")
    print("  uv run jimi migrate")
    print("  corepack pnpm dev")


if __name__ == "__main__":
    main()
