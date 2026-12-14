from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from apriv.baseline import load_baseline
from apriv.cli import main

requires_windows = pytest.mark.skipif(sys.platform != "win32", reason="requires the Windows NTFS adapter")


def test_help_lists_commands(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])
    assert exc_info.value.code == 0
    output = capsys.readouterr().out
    assert "capture" in output
    assert "verify" in output
    assert "validate-report" in output


def test_verify_requires_an_explicit_root_and_baseline(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["verify"])
    assert exc_info.value.code == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "--root" in output.err
    assert "--baseline" in output.err


@requires_windows
def test_capture_cli_returns_unique_field_and_saved_baseline(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    store = tmp_path / "store"
    exit_code = main([
        "capture", "--root", str(root), "--store", str(store),
        "--root-id", "ws-cli", "--recovery-point-id", "rp-cli", "--task-id", "task-cli",
    ])
    assert exit_code == 0
    output = json.loads(capsys.readouterr().out)
    assert output["status"] == "created"
    assert output["apriv_baseline_id"].startswith("bl-")
    assert output["trust_status"] == "not_evaluated"
    record, _ = load_baseline(output["record_path"])
    assert record["baseline_id"] == output["apriv_baseline_id"]
    assert record["task_id"] == "task-cli"


@requires_windows
def test_capture_cli_failure_does_not_return_created(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main([
        "capture", "--root", str(tmp_path / "missing"), "--store", str(tmp_path / "store"),
        "--root-id", "ws-cli", "--recovery-point-id", "rp-cli",
    ])
    assert exit_code == 1
    captured = capsys.readouterr()
    assert "error" in captured.err
    assert "created" not in captured.out
