import json
import tomllib
from pathlib import Path

import pytest
from new_module import create_module


def test_creates_a_complete_module(tmp_path: Path) -> None:
    name = 'Ali\'s "یادداشت" \\ notes'
    target = create_module("notes", name, tmp_path)

    assert target == tmp_path / "notes"
    files = [path for path in target.rglob("*") if path.is_file()]
    assert target / "src/jimi_module_notes/migrations/0001_first.py" in files
    assert not [p for p in files if "MODULE_" in p.as_posix() + p.read_text(encoding="utf-8")]
    project = tomllib.loads((target / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["description"] == name
    messages = json.loads((target / "web/src/en.json").read_text(encoding="utf-8"))
    assert messages["title"] == name
    for path in target.rglob("*.py"):
        compile(path.read_text(encoding="utf-8"), path.name, "exec")


@pytest.mark.parametrize(
    "id", ["core", "public", "information_schema", "pg_x", "../x", "Notes", "a-b", "", "x" * 41]
)
def test_refuses_bad_ids(tmp_path: Path, id: str) -> None:
    with pytest.raises(ValueError):
        create_module(id, "Name", tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("name", ["", "  ", "two\nlines"])
def test_refuses_bad_names(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError):
        create_module("notes", name, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_never_overwrites(tmp_path: Path) -> None:
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "mine.txt").write_text("keep")
    with pytest.raises(FileExistsError):
        create_module("notes", "Name", tmp_path)
    assert [path.name for path in (tmp_path / "notes").iterdir()] == ["mine.txt"]
