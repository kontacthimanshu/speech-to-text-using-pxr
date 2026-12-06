"""T014 - no ASR or pretrained-speech dependency may enter the runtime (Principle II, R-016)."""

from __future__ import annotations

import importlib
import importlib.util
import pkgutil
import sys
import tomllib
from pathlib import Path

import pare
from pare.guards.forbidden import FORBIDDEN_MODULES, FORBIDDEN_PACKAGES


def _locked_package_names(lock: Path) -> set[str]:
    data = tomllib.loads(lock.read_text(encoding="utf-8"))
    return {pkg["name"].lower().replace("_", "-") for pkg in data.get("package", [])}


def test_lock_file_has_no_forbidden_package(repo_root: Path) -> None:
    names = _locked_package_names(repo_root / "uv.lock")
    assert names, "uv.lock lists no packages"
    clash = names & {p.lower().replace("_", "-") for p in FORBIDDEN_PACKAGES}
    assert not clash, f"forbidden ASR/pretrained-speech packages in uv.lock: {sorted(clash)}"


def test_runtime_dependencies_are_the_declared_minimal_set(repo_root: Path) -> None:
    project = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    runtime = {dep.split("==")[0].split(">")[0] for dep in project["project"]["dependencies"]}
    assert runtime == {"numpy", "scipy", "pydantic", "psutil"}


def test_importing_every_pare_module_imports_nothing_forbidden() -> None:
    for info in pkgutil.walk_packages(pare.__path__, prefix="pare."):
        if info.name.startswith("pare.viz"):
            # viz is an optional extra (matplotlib); it is still checked when installed.
            try:
                importlib.import_module(info.name)
            except ModuleNotFoundError:
                continue
        else:
            importlib.import_module(info.name)
    loaded = {name.split(".")[0] for name in sys.modules}
    clash = loaded & set(FORBIDDEN_MODULES)
    assert not clash, f"pare imports forbidden modules: {sorted(clash)}"


# --- increment 002 (T006): recognition packages stay independent of providers and the CLI -----

import ast  # noqa: E402

RECOGNITION_PACKAGES = ("pare.matching", "pare.dictionary", "pare.recognition")
BANNED_PARE_PREFIXES = ("pare.corpus.providers", "pare.cli")
#: TTS engines and their runtimes: generation belongs to the corpus factory, never to inference.
TTS_MODULES = frozenset({"piper", "piper_tts", "onnxruntime", "pyttsx3", "gtts", "TTS", "espeakng"})


def _module_file(name: str) -> Path | None:
    spec = importlib.util.find_spec(name)
    return Path(spec.origin) if spec is not None and spec.origin else None


def _static_imports(path: Path, module: str) -> set[str]:
    """Absolute module names imported by ``path``, ignoring ``if TYPE_CHECKING:`` blocks."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    found: set[str] = set()

    def visit(node: ast.AST) -> None:
        if isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test):
            for child in node.orelse:
                visit(child)
            return
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = package.split(".")
                base = ".".join(parts[: len(parts) - node.level + 1] + ([base] if base else []))
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)
        for child in ast.iter_child_nodes(node):
            visit(child)

    visit(tree)
    return found


def _closure(roots: tuple[str, ...]) -> dict[str, str]:
    """Every module reachable from ``roots`` by static imports -> the module that imported it."""
    seen: dict[str, str] = {}
    todo: list[tuple[str, str]] = []
    for root in roots:
        pkg = importlib.import_module(root)
        todo.append((root, "<root>"))
        todo.extend(
            (info.name, root) for info in pkgutil.walk_packages(pkg.__path__, prefix=f"{root}.")
        )
    while todo:
        name, parent = todo.pop()
        if name in seen:
            continue
        seen[name] = parent
        if not name.startswith("pare"):
            continue
        try:
            path = _module_file(name)
        except (ImportError, ValueError):
            continue
        if path is None or path.suffix != ".py":
            continue
        todo.extend((dep, name) for dep in _static_imports(path, name) if dep)
    return seen


def test_recognition_packages_never_reach_providers_cli_or_tts() -> None:
    reached = _closure(RECOGNITION_PACKAGES)
    banned_pare = {
        name: via for name, via in reached.items() if name.startswith(BANNED_PARE_PREFIXES)
    }
    assert not banned_pare, f"recognition reaches banned pare modules: {banned_pare}"
    tops = {name.split(".")[0]: via for name, via in reached.items()}
    clash = {t: v for t, v in tops.items() if t in TTS_MODULES | set(FORBIDDEN_MODULES)}
    assert not clash, f"recognition reaches ASR/TTS modules: {clash}"


def test_import_closure_walker_sees_a_known_edge() -> None:
    """Guard against a vacuous pass: the walker must find pare.corpus.providers from the planner."""
    reached = _closure(("pare.corpus",))
    assert any(name.startswith("pare.corpus.providers") for name in reached)
