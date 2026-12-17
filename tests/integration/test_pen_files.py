"""Checks on the compiled drawing module (specs/004-public-blackboard/contracts/pen-module.md)."""

from pathlib import Path
from typing import Final

import pytest
from fastapi.testclient import TestClient

import website

_SOURCE: Final = Path(__file__).parents[2] / "blackboard-pen"
_COMPILED: Final = Path(website.__file__).parent / "static" / "blackboard-pen"
_BUILD: Final = "Run `mvn package` in blackboard-pen/ to build the drawing module (see README.md)."


def _contents(root: Path) -> dict[str, bytes]:
    """The files that the module is built from, by path."""
    files = [root / "pom.xml", *(path for path in root.glob("src/**/*") if path.is_file())]
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in files}


def test_module_is_up_to_date() -> None:
    """The compiled module was built from the current sources."""
    assert (_COMPILED / "pen.js").is_file(), f"The drawing module is missing. {_BUILD}"
    changed = _contents(_SOURCE).items() ^ _contents(_COMPILED / "source").items()
    assert not changed, f"Out of date: {sorted({name for name, _ in changed})}. {_BUILD}"


@pytest.mark.parametrize("name", ["pen.js", "start.js"])
def test_files_are_served(client: TestClient, name: str) -> None:
    """Browsers can load the module."""
    assert client.get(f"/static/blackboard-pen/{name}").status_code == 200


def test_loader_only_starts_the_module() -> None:
    """The only hand-written JavaScript is what starts the module (constitution I)."""
    loader = (_SOURCE / "src/main/static/start.js").read_text(encoding="utf-8")
    assert loader == 'import { main } from "./pen.js";\nmain([]);\n'


def test_module_needs_no_exception_to_the_security_policy() -> None:
    """Nothing builds code from text, and no JavaScript hides in the Java."""
    compiled = (_COMPILED / "pen.js").read_text(encoding="utf-8")
    assert "new Function" not in compiled
    assert "eval(" not in compiled
    for path in _SOURCE.glob("src/main/java/**/*.java"):
        assert "@JSBody" not in path.read_text(encoding="utf-8"), path
