"""Check which Python packages import which. Modules are found, so none is listed by hand."""

import sys
import tempfile
from pathlib import Path

from importlinter.cli import lint_imports

ROOT = Path(__file__).resolve().parent.parent


def contract(number: int, name: str, sources: list[str], forbidden: list[str]) -> list[str]:
    return [
        f"[importlinter:contract:{number}]",
        f"name = {name}",
        "type = forbidden",
        "source_modules =",
        *(f"    {package}" for package in sources),
        "forbidden_modules =",
        *(f"    {package}" for package in forbidden),
    ]


def main() -> int:
    modules = [f"jimi_module_{p.parent.name}" for p in ROOT.glob("modules/*/pyproject.toml")]
    lines = ["[importlinter]", "root_packages =", "    jimi_sdk", "    jimi_core"]
    lines += [f"    {module}" for module in modules]
    lines += contract(1, "The SDK imports nothing of Jimi", ["jimi_sdk"], ["jimi_core", *modules])
    if modules:
        lines += contract(2, "The core never imports a module", ["jimi_core"], modules)
    for number, module in enumerate(modules, 3):
        others = [other for other in modules if other != module]
        name = f"{module} imports only the SDK"
        lines += contract(number, name, [module], ["jimi_core", *others])

    with tempfile.TemporaryDirectory() as folder:
        config = Path(folder) / "importlinter.ini"
        config.write_text("\n".join(lines), encoding="utf-8")
        return lint_imports(config_filename=str(config), no_cache=True)


if __name__ == "__main__":
    sys.exit(main())
