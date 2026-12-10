from __future__ import annotations

from importlib import import_module

import pytest

import apriv


def test_version() -> None:
    assert apriv.__version__ == "0.1.0"


@pytest.mark.parametrize(
    "module_name",
    [
        "baseline",
        "canonical",
        "classify",
        "cli",
        "compare",
        "fs_adapter",
        "manifest",
        "models",
        "policy",
        "report",
        "verify",
    ],
)
def test_skeleton_module_imports(module_name: str) -> None:
    assert import_module(f"apriv.{module_name}").__name__ == f"apriv.{module_name}"
