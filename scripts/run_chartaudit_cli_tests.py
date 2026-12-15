"""Standalone self-test runner for the ChartAudit CLI (no pytest dependency).

Loads the three chartaudit_cli test modules and executes every ``test_*``
function directly, supplying a temporary directory for the ``tmp_path``
parameter. Prints PASS/FAIL per case and a summary; exits non-zero on failure.

Usage (from the repo root):

    .venv/Scripts/python.exe scripts/run_chartaudit_cli_tests.py
"""
from __future__ import annotations

import importlib.util
import inspect
import sys
import tempfile
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


def _ensure_pytest():
    """Provide a minimal ``pytest`` shim (raises) when pytest is not installed."""
    try:
        import pytest  # noqa: F401
        return
    except ImportError:
        pass
    import contextlib
    import types

    fake = types.ModuleType("pytest")

    @contextlib.contextmanager
    def raises(expected, **_kwargs):
        try:
            yield
        except expected:
            return
        raise AssertionError(f"did not raise {expected!r}")

    fake.raises = raises
    sys.modules["pytest"] = fake


_ensure_pytest()

MODULES = [
    REPO_ROOT / "backend" / "tests" / "test_chartaudit_cli_service.py",
    REPO_ROOT / "backend" / "tests" / "test_chartaudit_cli_mcp.py",
    REPO_ROOT / "backend" / "tests" / "test_chartaudit_cli_entry.py",
]


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    passed = 0
    failed = 0
    failures = []
    for path in MODULES:
        module = _load(path)
        for name, func in inspect.getmembers(module, inspect.isfunction):
            if not name.startswith("test_"):
                continue
            kwargs = {}
            if "tmp_path" in inspect.signature(func).parameters:
                kwargs["tmp_path"] = Path(tempfile.mkdtemp())
            try:
                func(**kwargs)
                passed += 1
                print(f"PASS  {path.stem}::{name}")
            except Exception as exc:  # noqa: BLE001 - report and continue
                failed += 1
                failures.append((path.stem, name, exc))
                print(f"FAIL  {path.stem}::{name}  -> {exc!r}")
                traceback.print_exc()

    total = passed + failed
    print("\n" + "=" * 60)
    print(f"SUMMARY  total={total}  passed={passed}  failed={failed}")
    print("=" * 60)
    if failures:
        for stem, name, exc in failures:
            print(f"  FAILED {stem}::{name}: {exc!r}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())