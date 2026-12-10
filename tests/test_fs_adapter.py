from __future__ import annotations

import ctypes
import hashlib
import os
import subprocess
from pathlib import Path

import pytest

import apriv.fs_adapter as fs
from apriv.models import CaptureError


def _scope(**changes) -> dict:
    value = {
        "root_id": "ws-test",
        "recovery_point_id": "rp-test",
        "expect_empty_root": False,
        "follow_symlinks": False,
        "case": "insensitive-preserving",
        "normalize": "none",
        "ignore": [],
        "ignore_mode": "glob-v1",
    }
    value.update(changes)
    return value


def _capture() -> dict:
    return {
        "started_at": "2026-01-01T00:00:00Z",
        "finished_at": "2026-01-01T00:00:01Z",
        "time_source": {"kind": "local", "identity": "test", "resolution": "1us", "deviation": "not measured"},
        "quiescence": "UNKNOWN",
        "adapter": "apriv-fs-adapter",
        "adapter_version": "0.1.0",
    }


def _provenance() -> dict[str, str]:
    return {"provider": "test", "identity": "tester", "policy_id": "apriv-default"}


def _capture_root(root: Path, **scope_changes):
    return fs.capture_workspace(root, _scope(**scope_changes), _capture(), _provenance())


def test_files_directories_empty_directory_and_binary_content(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    (tmp_path / "src").mkdir()
    content = b"a\r\n\x00b\n"
    (tmp_path / "src" / "data.bin").write_bytes(content)
    result = _capture_root(tmp_path)

    assert [entry["p"] for entry in result.manifest["entries"]] == ["empty", "src", "src/data.bin"]
    file_entry = result.manifest["entries"][2]
    assert file_entry == {
        "p": "src/data.bin", "t": "f", "s": len(content),
        "h": "sha256:" + hashlib.sha256(content).hexdigest(),
    }
    assert result.issues == ()


def test_empty_root_requires_explicit_declaration(tmp_path: Path) -> None:
    with pytest.raises(CaptureError, match="expect_empty_root"):
        _capture_root(tmp_path)
    result = _capture_root(tmp_path, expect_empty_root=True)
    assert result.manifest["entries"] == []


def test_missing_root_and_file_root_fail_without_manifest(tmp_path: Path) -> None:
    with pytest.raises(CaptureError):
        _capture_root(tmp_path / "missing")
    file_path = tmp_path / "file"
    file_path.write_bytes(b"x")
    with pytest.raises(CaptureError, match="real directory"):
        _capture_root(file_path)


def test_ignore_rules_do_not_hash_or_list_ignored_paths(tmp_path: Path) -> None:
    (tmp_path / "a.log").write_bytes(b"secret")
    (tmp_path / "keep.txt").write_bytes(b"keep")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "nested").mkdir()
    (tmp_path / "node_modules" / "nested" / "x.js").write_bytes(b"x")
    result = _capture_root(tmp_path, ignore=["*.log", "node_modules/"])

    assert [entry["p"] for entry in result.manifest["entries"]] == ["keep.txt"]
    assert result.ignored_path_count == 4
    assert b"secret" not in str(result.manifest).encode()


def test_nfc_collision_fails_closed_on_windows(tmp_path: Path) -> None:
    (tmp_path / "a\u0301.txt").write_bytes(b"1")
    (tmp_path / "\u00e1.txt").write_bytes(b"2")
    with pytest.raises(CaptureError, match="collision"):
        _capture_root(tmp_path, normalize="nfc")


def test_case_collision_detection_is_not_filesystem_dependent() -> None:
    entries = [{"p": "A.txt"}, {"p": "a.txt"}]
    with pytest.raises(CaptureError, match="collision"):
        fs._check_collisions(entries, "insensitive-preserving")


def test_directory_enumeration_denial_is_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    denied = tmp_path / "denied"
    denied.mkdir()
    original = os.scandir

    def scan(path):
        if Path(path) == denied:
            raise PermissionError(13, "simulated Windows access denied", str(path))
        return original(path)

    monkeypatch.setattr(fs.os, "scandir", scan)
    result = _capture_root(tmp_path)
    assert result.manifest["entries"] == [{"p": "denied", "t": "d", "obs": "denied"}]
    assert result.issues[0].kind == "denied"


def test_unidentifiable_child_aborts_instead_of_dropping_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    child = tmp_path / "child"
    child.write_bytes(b"x")
    original = os.lstat

    def identify(path):
        if Path(path) == child:
            raise PermissionError(13, "simulated identify failure", str(path))
        return original(path)

    monkeypatch.setattr(fs.os, "lstat", identify)
    with pytest.raises(CaptureError, match="cannot identify"):
        _capture_root(tmp_path)


def test_file_change_during_hash_is_a_coverage_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    child = tmp_path / "changing.bin"
    child.write_bytes(b"before")
    original = os.lstat
    calls = 0

    def changing(path):
        nonlocal calls
        if Path(path) == child:
            calls += 1
            if calls == 2:
                child.write_bytes(b"after!")
        return original(path)

    monkeypatch.setattr(fs.os, "lstat", changing)
    result = _capture_root(tmp_path)
    entry = result.manifest["entries"][0]
    assert entry["obs"] == "io_error"
    assert "h" not in entry
    assert result.issues[0].kind == "unstable"


def test_windows_exclusive_file_lock_is_not_silently_ignored(tmp_path: Path) -> None:
    if os.name != "nt":
        pytest.skip("Windows file-lock behavior")
    child = tmp_path / "locked.bin"
    child.write_bytes(b"locked")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = [
        ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
    ]
    create_file.restype = ctypes.c_void_p
    handle = create_file(str(child), 0x80000000, 0, None, 3, 0x80, None)
    invalid = ctypes.c_void_p(-1).value
    if handle == invalid:
        pytest.skip(f"CreateFileW failed: {ctypes.get_last_error()}")
    try:
        result = _capture_root(tmp_path)
    finally:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))
    entry = result.manifest["entries"][0]
    assert entry["obs"] == "denied"
    assert "h" not in entry
    assert result.issues[0].kind == "denied"


def test_symlink_and_dangling_link_targets_when_permitted(tmp_path: Path) -> None:
    (tmp_path / "target.txt").write_bytes(b"target")
    try:
        os.symlink("target.txt", tmp_path / "link")
        os.symlink("missing.txt", tmp_path / "dangling")
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Windows symlink creation is unavailable: {exc}")
    result = _capture_root(tmp_path)
    links = {entry["p"]: entry["lt"] for entry in result.manifest["entries"] if entry["t"] == "l"}
    assert links == {"dangling": "missing.txt", "link": "target.txt"}


def test_windows_junction_is_unsupported_and_not_followed(tmp_path: Path) -> None:
    if os.name != "nt":
        pytest.skip("Windows junction behavior")
    target = tmp_path / "target"
    target.mkdir()
    (target / "inside.txt").write_bytes(b"inside")
    junction = tmp_path / "junction"
    completed = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(junction), str(target)],
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        pytest.skip(f"Windows junction creation is unavailable: {completed.stdout}{completed.stderr}")
    result = _capture_root(tmp_path)
    entries = {entry["p"]: entry for entry in result.manifest["entries"]}
    assert entries["junction"]["t"] == "o"
    assert "junction/inside.txt" not in entries
    assert any(issue.path == "junction" and issue.kind == "unsupported" for issue in result.issues)


def test_mtime_only_change_does_not_change_root_hash(tmp_path: Path) -> None:
    child = tmp_path / "a.txt"
    child.write_bytes(b"same")
    first = _capture_root(tmp_path)
    os.utime(child, ns=(1_000_000_000, 1_000_000_000))
    second = _capture_root(tmp_path)
    assert first.manifest["root_hash"] == second.manifest["root_hash"]
