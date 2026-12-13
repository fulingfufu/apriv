from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

import apriv.fs_adapter as fs
import apriv.verify as verify
from apriv.canonical import canonical_bytes, sha256_prefixed
from apriv.cli import main
from apriv.manifest import manifest_digest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="requires the Windows NTFS adapter")

BEFORE = b"alpha\n"
AFTER = b"omega\n"
RELATIVE_PATH = "payload/state.bin"


@pytest.fixture
def baseline_workspace(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> tuple[Path, Path, Path]:
    root = tmp_path / "workspace"
    file = root / RELATIVE_PATH
    file.parent.mkdir(parents=True)
    file.write_bytes(BEFORE)
    assert main([
        "capture", "--root", str(root), "--store", str(tmp_path / "store"),
        "--root-id", "ws-first-fixture", "--recovery-point-id", "rp-first-fixture",
    ]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    return root, file, Path(json.loads(output.out)["record_path"])


def test_verify_real_same_size_change_is_diagnostic(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    root, file, record = baseline_workspace
    manifest = record.with_name("manifest.json")
    saved_bytes = (record.read_bytes(), manifest.read_bytes())
    assert file.stat().st_size == len(BEFORE) == len(AFTER)
    with file.open("r+b") as stream:
        assert stream.write(AFTER) == len(AFTER)
    assert file.stat().st_size == len(BEFORE)

    policy_doc = Path(__file__).resolve().parents[1] / "docs" / "POLICY.md"
    expected_policy = json.loads(policy_doc.read_text(encoding="utf-8").split("```json\n", 1)[1].split("```", 1)[0])
    for _ in range(2):
        assert main(["verify", "--root", str(root), "--baseline", str(record)]) == 2
        output = capsys.readouterr()
        assert output.err == ""
        report = json.loads(output.out)
        assert report["comparison"] == {"performed": True, "outcome": "DIFFERENCES"}
        assert report["discrepancies"] == [{
            "p": RELATIVE_PATH,
            "kind": "CONTENT_CHANGED",
            "baseline": {"p": RELATIVE_PATH, "t": "f", "s": len(BEFORE), "h": "sha256:" + hashlib.sha256(BEFORE).hexdigest()},
            "observed": {"p": RELATIVE_PATH, "t": "f", "s": len(AFTER), "h": "sha256:" + hashlib.sha256(AFTER).hexdigest()},
        }]
        assert report["coverage_gaps"] == []
        assert report["evidence"]["policy_instance"] == expected_policy
        assert report["policy"]["policy_digest"] == sha256_prefixed(canonical_bytes(expected_policy))
        assert report["baseline"]["validated"] is True
        assert report["baseline"]["record_digest"]["held_at"] == "report"
        assert report["baseline"]["dimensions"]["integrity"] == "not_established"
        assert report["baseline"]["dimensions"]["relevance"] == "declared_only"
        assert report["baseline"]["integrity_arrangement"] == "unprotected"
        assert report["result"] == "UNKNOWN"
        assert report["diagnostic_only"] is True
        assert report["result_reasons"] == [
            "integrity_reference", "unsigned_baseline",
            "baseline_dimension:capture_context", "baseline_dimension:completeness",
            "baseline_dimension:integrity", "baseline_dimension:provenance", "baseline_dimension:relevance",
            "control_level", "isolation_level", "quiescence",
        ]
        assert report["result_reason"] == report["result_reasons"][0]
        assert "out of scope metadata: hard-link identity" in report["limitations"]
        assert "out of scope metadata: alternate data stream contents" in report["limitations"]
        assert "Alternate data streams and hard links are not probed per object." in report["limitations"]
        for side in ("baseline", "observed"):
            evidence_manifest = report["evidence"][side]["manifest"]
            assert evidence_manifest["entries"][0] == {"p": "payload", "t": "d"}
            assert report[side]["manifest_digest"] == manifest_digest(evidence_manifest)

    assert (record.read_bytes(), manifest.read_bytes()) == saved_bytes
    assert set(record.parent.iterdir()) == {record, manifest}


def test_verify_retains_real_file_read_failure_as_coverage_gap(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    import msvcrt

    root, file, record = baseline_workspace
    file.write_bytes(AFTER)
    with file.open("r+b") as holder:
        msvcrt.locking(holder.fileno(), msvcrt.LK_NBLCK, len(AFTER))
        try:
            assert main(["verify", "--root", str(root), "--baseline", str(record)]) == 2
        finally:
            msvcrt.locking(holder.fileno(), msvcrt.LK_UNLCK, len(AFTER))
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["comparison"] == {"performed": True, "outcome": "MATCH"}
    assert report["discrepancies"] == []
    gap, = report["coverage_gaps"]
    assert gap["kind"] == "COVERAGE_GAP"
    assert gap["p"] == RELATIVE_PATH
    assert gap["baseline"]["s"] == len(BEFORE)
    assert gap["observed"] == {"p": RELATIVE_PATH, "t": "f", "s": len(AFTER), "obs": "io_error"}
    assert gap["observed"] in report["evidence"]["observed"]["manifest"]["entries"]
    issue, = report["evidence"]["observed"]["collection_issues"]
    assert issue["path"] == RELATIVE_PATH
    assert "winerror=33" in issue["detail"]
    assert report["diagnostic_only"] is True
    assert report["result"] == "UNKNOWN"
    assert report["result_reasons"][-4:] == ["coverage_gap", "control_level", "isolation_level", "quiescence"]


@pytest.mark.parametrize("failure", ["invalid_manifest", "empty_workspace", "join_failure", "unstable_root"])
def test_verify_operation_failure_emits_no_verdict(
    failure: str,
    baseline_workspace: tuple[Path, Path, Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, file, record = baseline_workspace
    if failure == "invalid_manifest":
        manifest = record.with_name("manifest.json")
        invalid = json.loads(manifest.read_bytes())
        invalid["root_hash"] = "sha256:" + "0" * 64
        manifest.write_text(json.dumps(invalid), encoding="utf-8")
        expected_error = "root_hash mismatch"
    elif failure == "empty_workspace":
        file.unlink()
        file.parent.rmdir()
        expected_error = "empty entries require explicit expect_empty_root=true"
    elif failure == "join_failure":
        def fail_join(*args: object) -> None:
            raise OSError("injected join failure")

        monkeypatch.setattr(verify, "compare_manifests", fail_join)
        expected_error = "injected join failure"
    else:
        scan = fs._scan_directory

        def signal_unstable_root(handle, path, parts, scope, matcher):
            entries, issues, ignored, unstable = scan(handle, path, parts, scope, matcher)
            return entries, issues, ignored, unstable or not parts

        monkeypatch.setattr(fs, "_scan_directory", signal_unstable_root)
        expected_error = "workspace root changed while it was being enumerated"

    assert main(["verify", "--root", str(root), "--baseline", str(record)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert expected_error in output.err
