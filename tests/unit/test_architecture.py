"""Tests of the layer rules of the architecture (NFA-21, AE-01)."""

import ast
import sys
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "praxisrecall"
#: Imports a layer may use besides the standard library: its own layer,
#: the layers below it and the libraries it needs. Only the package web
#: uses Flask; the domain needs no library at all (AE-01).
ALLOWED = {
    "domain": ("praxisrecall.domain",),
    "persistence": (
        "praxisrecall.domain",
        "praxisrecall.persistence",
        "sqlalchemy",
    ),
    "services": (
        "praxisrecall.config",
        "praxisrecall.domain",
        "praxisrecall.persistence",
        "praxisrecall.services",
        "sqlalchemy",
        "werkzeug.security",
    ),
}


def imported_modules(path: Path) -> set[str]:
    """Return the modules that a source file imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"relative import in {path.name}"
            modules.add(node.module)
    return modules


def permitted(module: str, prefixes: tuple[str, ...]) -> bool:
    """Return True if a layer may import the module."""
    if module.split(".")[0] in sys.stdlib_module_names:
        return True
    if module == "praxisrecall":
        return True
    return any(
        module == prefix or module.startswith(f"{prefix}.")
        for prefix in prefixes
    )


@pytest.mark.parametrize("layer", sorted(ALLOWED))
def test_layers_depend_only_on_layers_below(layer):
    """Business logic and data access work without the web layer."""
    files = sorted((PACKAGE / layer).glob("*.py"))
    assert files
    for path in files:
        for module in imported_modules(path):
            assert permitted(module, ALLOWED[layer]), (path.name, module)


def test_only_the_web_layer_uses_flask():
    """Flask and Jinja stay in the presentation layer (NFA-21)."""
    users = {
        path.relative_to(PACKAGE).parts[0]
        for path in PACKAGE.rglob("*.py")
        if any(
            module.split(".")[0] in ("flask", "jinja2")
            for module in imported_modules(path)
        )
    }
    assert users == {"web"}
