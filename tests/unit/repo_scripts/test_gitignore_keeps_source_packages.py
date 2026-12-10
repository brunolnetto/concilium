"""Hatchling builds the wheel honouring .gitignore: an unanchored pattern that
matches a source package silently drops it from the wheel (and the Docker image).

Regression: ``observability/`` (meant for the root telemetry folder) excluded
``concilium/infrastructure/observability`` and broke ``pip install .``.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def test_no_source_package_is_gitignored() -> None:
    if not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    packages = sorted(
        str(init.parent.relative_to(ROOT)) + "/" for init in (ROOT / "src" / "concilium").rglob("__init__.py")
    )
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "--stdin"],
        cwd=ROOT,
        input="\n".join(packages),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.stdout.split() == [], f"source packages ignored by .gitignore: {result.stdout.split()}"
