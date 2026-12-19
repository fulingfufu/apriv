from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

import apriv.baseline as baseline
import apriv.fs_adapter as fs
from apriv.baseline import create_baseline, load_baseline
from apriv.canonical import canonical_bytes, sha256_prefixed
from apriv.manifest import build_manifest, manifest_digest
from apriv.models import BaselineStoreError, CaptureError

pytestmark = pytest.mark.skipif(os.name != "nt", reason="requires the Windows NTFS adapter")


def _options(root: Path, store: Path, **changes) -> dict:
    value = {
        "root": root,
        "store": store,
        "root_id": "ws-test",
        "recovery_point_id": "rp-test",
        "task_id": "task-test",
        "provider": "test",
        "identity": "tester",
        "policy_id": "apriv-default",
        "quiescence": "UNKNOWN",
        "expect_empty_root": False,
        "case": "insensitive-preserving",
        "normalize": "none",
        "ignore": [],
        "time_source_identity": "test clock",
    }
    value.update(changes)
    return value


def _make_junction(link: Path, target: Path) -> None:
    completed = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, f"mklink failed ({completed.returncode}): {completed.stdout}{completed.stderr}"


def _snapshot(root: Path) -> dict[str, tuple]:
    result: dict[str, tuple] = {}
    for directory, directories, files in os.walk(root, followlinks=False):
        current = Path(directory)
        for name in directories + files:
            path = current / name
            relative = path.relative_to(root).as_posix()
            metadata = os.lstat(path)
            if path.is_symlink():
                value = ("l", os.readlink(path), metadata.st_mtime_ns)
            elif path.is_dir():
                value = ("d", metadata.st_mtime_ns)
            else:
                value = ("f", path.read_bytes(), metadata.st_mtime_ns)
            result[relative] = value
    return result


def test_saved_baseline_can_be_read_back_and_is_not_marked_trusted(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    result = create_baseline(**_options(root, tmp_path / "store"))

    record, manifest = load_baseline(result.record_path)
    assert record == result.record
    assert record["baseline_id"].startswith("bl-")
    assert record["task_id"] == "task-test"
    assert record["trust_status"] == "not_evaluated"
    assert record["creation_status"] == "created"
    assert record["integrity_arrangement"] == "unprotected"
    assert manifest["entries"][0]["h"].startswith("sha256:")
    assert not result.manifest_path.read_bytes().endswith(b"\n")
    assert not result.record_path.read_bytes().endswith(b"\n")


def test_baseline_ids_are_unique(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    store = tmp_path / "store"
    first = create_baseline(**_options(root, store))
    second = create_baseline(**_options(root, store))
    assert first.record["baseline_id"] != second.record["baseline_id"]


def test_store_inside_workspace_is_rejected_before_capture(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    with pytest.raises(BaselineStoreError, match="outside"):
        create_baseline(**_options(root, root / "store"))
    assert not (root / "store").exists()


def test_read_back_failure_removes_selectable_record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")

    def fail_read_back(path):
        raise BaselineStoreError("simulated read-back failure")

    monkeypatch.setattr(baseline, "load_baseline", fail_read_back)
    with pytest.raises(BaselineStoreError, match="read-back"):
        create_baseline(**_options(root, tmp_path / "store"))
    assert not list((tmp_path / "store").glob("*/record.json"))


def test_tampered_saved_record_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    result = create_baseline(**_options(root, tmp_path / "store"))
    value = json.loads(result.record_path.read_text(encoding="utf-8"))
    value["root_hash"] = "sha256:" + "0" * 64
    result.record_path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(BaselineStoreError):
        load_baseline(result.record_path)


def test_capture_does_not_modify_workspace(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "empty").mkdir()
    (root / "a.txt").write_bytes(b"a\r\n\x00")
    before = _snapshot(root)
    result = create_baseline(**_options(root, tmp_path / "store"))
    after = _snapshot(root)

    assert after == before
    assert root not in result.record_path.parents
    assert root not in result.manifest_path.parents


# --- P0-1 root acquisition through the baseline entry point -----------------


def test_junction_root_via_create_baseline_leaves_no_store(tmp_path: Path) -> None:
    """B2: a rejected root must fail before anything is written to the store."""
    target = tmp_path / "target"
    target.mkdir()
    (target / "a.txt").write_bytes(b"a")
    junction = tmp_path / "jnk"
    _make_junction(junction, target)
    store = tmp_path / "store"
    with pytest.raises(CaptureError, match="reparse point"):
        create_baseline(**_options(junction, store))
    assert not store.exists()


def test_intermediate_junction_via_create_baseline_leaves_no_store(tmp_path: Path) -> None:
    """B3 (second entry point): the intermediate component is refused, no store residue."""
    target = tmp_path / "target"
    (target / "ws").mkdir(parents=True)
    (target / "ws" / "a.txt").write_bytes(b"a")
    junction = tmp_path / "jnk"
    _make_junction(junction, target)
    store = tmp_path / "store"
    with pytest.raises(CaptureError, match="reparse point"):
        create_baseline(**_options(junction / "ws", store))
    assert not store.exists()


def test_nested_store_inside_workspace_is_rejected_before_capture(tmp_path: Path) -> None:
    """B13: the store check still uses the pinned root's own path."""
    root = tmp_path / "workspace"
    (root / "sub").mkdir(parents=True)
    (root / "a.txt").write_bytes(b"a")
    with pytest.raises(BaselineStoreError, match="outside"):
        create_baseline(**_options(root, root / "sub" / "store"))
    assert not (root / "sub" / "store").exists()
    with pytest.raises(BaselineStoreError, match="outside"):
        create_baseline(**_options(root, root))


def test_baseline_releases_the_root_after_capture(tmp_path: Path) -> None:
    """B11 at the baseline level: the workspace can be renamed once capture returns."""
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    create_baseline(**_options(root, tmp_path / "store"))
    os.rename(root, tmp_path / "workspace-renamed")


# --- P2-02: baseline store object binding ----------------------------------


def test_static_junction_store_pointing_to_workspace_is_rejected_without_writes(
    tmp_path: Path,
) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    alias = tmp_path / "alias"
    _make_junction(alias, root)
    try:
        with pytest.raises(BaselineStoreError, match="outside"):
            create_baseline(**_options(root, alias / "evidence"))
    finally:
        if os.path.lexists(alias):
            os.rmdir(alias)
    assert not (root / "evidence").exists()
    assert sorted(path.name for path in root.iterdir()) == ["a.txt"]


@pytest.mark.parametrize("target", ["ancestor", "store"])
def test_store_namespace_identity_change_rejects_publish(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str,
) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    store = tmp_path / "store"
    if target == "store":
        store.mkdir()
    watched = os.path.normcase(str(tmp_path if target == "ancestor" else store))
    original = fs._open_component
    calls: dict[str, int] = {}

    def drifting(component: str, label: str, *, missing_ok: bool = False):
        opened = original(component, label, missing_ok=missing_ok)
        if (
            opened is not None
            and label.startswith("baseline store")
            and os.path.normcase(component) == watched
        ):
            calls[component] = calls.get(component, 0) + 1
            if calls[component] >= 2:
                handle, identity = opened
                changed = bytes([identity[1][0] ^ 0xFF]) + identity[1][1:]
                return handle, (identity[0], changed)
        return opened

    monkeypatch.setattr(fs, "_open_component", drifting)
    with pytest.raises(BaselineStoreError, match="identity changed"):
        create_baseline(**_options(root, store))
    if target == "ancestor":
        assert not store.exists()
    else:
        assert not list(store.glob("bl-*"))


def test_publish_failure_leaves_no_baseline_directory_or_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    store = tmp_path / "store"
    original = baseline._write_pinned_file
    writes = {"count": 0}

    def fail_record_write(path: str, data: bytes, label: str):
        writes["count"] += 1
        if writes["count"] == 2:
            raise BaselineStoreError("simulated record write failure")
        return original(path, data, label)

    monkeypatch.setattr(baseline, "_write_pinned_file", fail_record_write)
    with pytest.raises(BaselineStoreError, match="record write failure"):
        create_baseline(**_options(root, store))
    assert not list(store.glob("bl-*"))
    assert not list(store.rglob("record.json"))
    assert not list(store.rglob("manifest.json"))
    assert not list(store.rglob("*.tmp"))


# --- P2-03: manifest-derivable semantic cross-checks -----------------------


def _simple_baseline(tmp_path: Path, **changes):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    return create_baseline(**_options(root, tmp_path / "store", **changes))


def test_tampered_ignore_digest_is_rejected(tmp_path: Path) -> None:
    result = _simple_baseline(tmp_path)
    record = json.loads(result.record_path.read_text(encoding="utf-8"))
    record["ignore_digest"] = sha256_prefixed(canonical_bytes(["*.log"]))
    result.record_path.write_bytes(canonical_bytes(record))
    with pytest.raises(BaselineStoreError, match="ignore_digest"):
        load_baseline(result.record_path)


def test_manifest_derived_coverage_gap_is_required_and_unstable_kind_is_accepted(
    tmp_path: Path,
) -> None:
    result = _simple_baseline(tmp_path)
    saved = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    rebuilt = build_manifest(
        saved["scope"], saved["capture"],
        [{"p": "a.txt", "t": "f", "s": 1, "obs": "io_error"}],
        saved["provenance"],
    )
    result.manifest_path.write_bytes(canonical_bytes(rebuilt))
    record = json.loads(result.record_path.read_text(encoding="utf-8"))
    record["root_hash"] = rebuilt["root_hash"]
    record["manifest_digest"] = manifest_digest(rebuilt)
    record["coverage_gaps"] = []
    result.record_path.write_bytes(canonical_bytes(record))
    with pytest.raises(BaselineStoreError, match="coverage_gaps"):
        load_baseline(result.record_path)

    for kind in ("io_error", "unstable"):
        record["coverage_gaps"] = [
            {"path": "a.txt", "kind": kind, "detail": "simulated observation"},
        ]
        result.record_path.write_bytes(canonical_bytes(record))
        loaded_record, loaded_manifest = load_baseline(result.record_path)
        assert loaded_record == record
        assert loaded_manifest == rebuilt


def test_reparse_other_entry_requires_unsupported_gap(tmp_path: Path) -> None:
    result = _simple_baseline(tmp_path)
    saved = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    rebuilt = build_manifest(
        saved["scope"], saved["capture"], [{"p": "a.txt", "t": "o"}], saved["provenance"],
    )
    result.manifest_path.write_bytes(canonical_bytes(rebuilt))
    record = json.loads(result.record_path.read_text(encoding="utf-8"))
    record["root_hash"] = rebuilt["root_hash"]
    record["manifest_digest"] = manifest_digest(rebuilt)
    record["coverage_gaps"] = []
    result.record_path.write_bytes(canonical_bytes(record))
    with pytest.raises(BaselineStoreError, match="coverage_gaps"):
        load_baseline(result.record_path)

    record["coverage_gaps"] = [
        {"path": "a.txt", "kind": "unsupported", "detail": "simulated reparse point"},
    ]
    result.record_path.write_bytes(canonical_bytes(record))
    loaded_record, _ = load_baseline(result.record_path)
    assert loaded_record == record


def test_non_manifest_collection_issue_is_accepted(tmp_path: Path) -> None:
    result = _simple_baseline(tmp_path)
    record = json.loads(result.record_path.read_text(encoding="utf-8"))
    record["coverage_gaps"].append({
        "path": "ignored-dir",
        "kind": "unstable",
        "detail": "directory changed while it was being enumerated",
    })
    result.record_path.write_bytes(canonical_bytes(record))
    loaded_record, _ = load_baseline(result.record_path)
    assert loaded_record == record


def test_ignored_parent_instability_reaches_record_and_loads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "workspace"
    cache = root / "cache"
    cache.mkdir(parents=True)
    (cache / "keep.bin").write_bytes(b"x")
    original = fs._scan_directory

    def signal(handle, path, parts, scope, matcher):
        entries, issues, ignored, unstable = original(handle, path, parts, scope, matcher)
        return entries, issues, ignored, unstable or parts == ("cache",)

    monkeypatch.setattr(fs, "_scan_directory", signal)
    result = create_baseline(**_options(root, tmp_path / "store", ignore=["cache"]))
    record, manifest = load_baseline(result.record_path)
    assert [entry["p"] for entry in manifest["entries"]] == ["cache/keep.bin"]
    assert record["ignored_path_count"] == 1
    assert any(
        issue["path"] == "cache" and issue["kind"] == "unstable"
        for issue in record["coverage_gaps"]
    )


def test_invalid_trust_status_is_still_rejected(tmp_path: Path) -> None:
    result = _simple_baseline(tmp_path)
    record = json.loads(result.record_path.read_text(encoding="utf-8"))
    record["trust_status"] = "trusted"
    result.record_path.write_bytes(canonical_bytes(record))
    with pytest.raises(BaselineStoreError, match="trust"):
        load_baseline(result.record_path)
