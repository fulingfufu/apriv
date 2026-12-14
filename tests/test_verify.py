from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

import apriv.fs_adapter as fs
import apriv.verify as verify
from apriv.canonical import canonical_bytes, sha256_prefixed
from apriv.cli import main
from apriv.manifest import build_manifest, manifest_digest
from apriv.models import CaptureResult, CollectionIssue
from apriv.report_schema import ReportSchemaError

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="requires the Windows NTFS adapter")

BEFORE = b"alpha\n"
AFTER = b"omega\n"
RELATIVE_PATH = "payload/state.bin"
UNAVAILABLE_MANIFEST_REFERENCE = {
    "manifest_id": None, "manifest_digest": None, "root_hash": None, "scope_hash": None,
}
DEFAULT_REASONS = [
    "integrity_reference", "unsigned_baseline",
    "baseline_dimension:capture_context", "baseline_dimension:completeness",
    "baseline_dimension:integrity", "baseline_dimension:provenance", "baseline_dimension:relevance",
    "control_level", "isolation_level", "quiescence",
]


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
        assert report["baseline"]["integrity_arrangement_status"] == "declared_only"
        _assert_independence_declarations(report, invocation_component="apriv-cli")
        assert report["result"] == "UNKNOWN"
        assert report["diagnostic_only"] is True
        assert report["result_reasons"] == DEFAULT_REASONS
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


@pytest.mark.parametrize("failure", [
    "missing_record", "missing_manifest", "manifest_read_failure", "unsupported_reference",
    "empty_workspace", "join_failure", "unstable_root",
])
def test_verify_operation_failure_emits_no_verdict(
    failure: str,
    baseline_workspace: tuple[Path, Path, Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, file, record = baseline_workspace
    if failure == "missing_record":
        record.unlink()
        expected_error = "cannot resolve the selected record's manifest"
    elif failure == "missing_manifest":
        record.with_name("manifest.json").unlink()
        expected_error = "cannot read the selected manifest"
    elif failure == "manifest_read_failure":
        manifest = record.with_name("manifest.json")
        read = Path.read_bytes

        def fail_read(path: Path) -> bytes:
            if path == manifest:
                raise OSError("injected manifest read failure")
            return read(path)

        monkeypatch.setattr(Path, "read_bytes", fail_read)
        expected_error = "injected manifest read failure"
    elif failure == "unsupported_reference":
        document = json.loads(record.read_bytes())
        document["manifest_path"] = "../manifest.json"
        record.write_bytes(canonical_bytes(document))
        expected_error = "unsupported manifest reference"
    elif failure == "empty_workspace":
        file.unlink()
        file.parent.rmdir()
        expected_error = "empty entries require explicit expect_empty_root=true"
    elif failure == "join_failure":
        def fail_join(*args: object) -> None:
            raise OSError("injected join failure")

        monkeypatch.setattr(verify, "join_manifests", fail_join)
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


def _assert_independence_declarations(report: dict, *, invocation_component: str | None) -> None:
    independence = report["independence"]
    control = independence["control"]
    assert control["declared"] == control["substantiated"] == "UNKNOWN"
    assert control["invocation_component"] == invocation_component
    assert control["trigger_component"] is None
    assert control["trigger_identity"] is None
    assert control["limitations"]
    assert independence["isolation"] == {
        "declared": "UNKNOWN", "substantiated": "UNKNOWN",
        "separate_process": None, "shared_failure_domains": None,
    }
    assert independence["evaluated_party_write_paths"] == [
        "baseline store unknown", "evidence store unknown", "report destination unknown",
    ]
    assert report["time_source"]["kind"] == "local"
    assert report["time_source"]["trust_boundary"] == "unknown"


def test_verify_schema_validation_failure_is_fail_closed(
    baseline_workspace: tuple[Path, Path, Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _, record_path = baseline_workspace

    def reject_report(report: dict) -> None:
        raise ReportSchemaError(["/synthetic: rejected report"])

    monkeypatch.setattr(verify, "validate_report", reject_report)
    with pytest.raises(ReportSchemaError):
        verify.verify_workspace(
            root=root, record_path=record_path, identity="fixture-observer",
        )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""

    assert main(["verify", "--root", str(root), "--baseline", str(record_path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "apriv verify: error:" in captured.err
    assert "synthetic" in captured.err


def test_verify_observer_identity_does_not_supply_trigger_identity(
    baseline_workspace: tuple[Path, Path, Path],
) -> None:
    root, _, record_path = baseline_workspace
    observer = "fixture-observer"
    report = verify.verify_workspace(root=root, record_path=record_path, identity=observer)
    assert report["comparison"] == {"performed": True, "outcome": "MATCH"}
    assert report["evidence"]["observed"]["manifest"]["provenance"]["identity"] == observer
    _assert_independence_declarations(report, invocation_component=None)


def _assert_v_report(exit_code: int, stdout: str | bytes, stderr: str | bytes, reasons: list[str]) -> dict:
    assert exit_code == 2, stderr
    assert stdout.strip()
    assert not stderr
    report = json.loads(stdout)
    assert report["report_schema"] == "apriv-report/0.1"
    assert report["result"] == "UNKNOWN"
    assert report["result_reason"] == reasons[0]
    assert report["result_reasons"] == reasons + DEFAULT_REASONS
    assert report["comparison"] == {"performed": False, "outcome": "NOT_PERFORMED"}
    assert report["discrepancies"] == []
    assert report["coverage_gaps"] == []
    assert report["diagnostic_only"] is False
    assert report["invariant_set"] == {"applied": "domain_default", "explicit": False}
    assert "Join coverage was not evaluated." in report["scope"]["coverage_note"]
    note, = [note for note in report["limitations"] if note.startswith("Comparison was blocked")]
    assert note == (
        f"Comparison was blocked by V-class reasons ({', '.join(reasons)}). "
        "Differences and invariant satisfaction were not evaluated. "
        "T-class reasons describe unmet trust requirements. "
        "P-class reasons describe unmet requirements for PASS only."
    )
    assert "coverage_gap" not in report["result_reasons"]
    _assert_independence_declarations(report, invocation_component="apriv-cli")
    return report


def _assert_report_scope(report: dict, expected: dict | None) -> None:
    scope = report["scope"]
    assert scope["include"] is None
    assert scope["root_id"] == (expected["root_id"] if expected is not None else None)
    assert scope["recovery_point_id"] == (expected["recovery_point_id"] if expected is not None else None)
    assert scope["exclude"] == (expected["ignore"] if expected is not None else None)


def _record_with_manifest(record_path: Path, manifest: dict) -> None:
    record = json.loads(record_path.read_bytes())
    record.update(root_hash=manifest["root_hash"], manifest_digest=manifest_digest(manifest))
    record_path.write_bytes(canonical_bytes(record))
    record_path.with_name("manifest.json").write_bytes(canonical_bytes(manifest))


def _manifest_with_paths(template: dict, paths: tuple[str, str], **scope_changes: str) -> dict:
    entries = [
        {"p": path, "t": "f", "s": 1, "h": sha256_prefixed(content)}
        for path, content in zip(paths, (b"1", b"2"), strict=True)
    ]
    return build_manifest(
        dict(template["scope"], **scope_changes), template["capture"], entries, template["provenance"],
    )


@pytest.fixture(params=[
    pytest.param(("A.txt", "a.txt", "none"), id="F07-case-collision"),
    pytest.param(("a\u0301.txt", "\u00e1.txt", "nfc"), id="F26-normalize-collision"),
])
def collision_vector(request: pytest.FixtureRequest, baseline_workspace: tuple[Path, Path, Path]) -> dict:
    _, _, record_path = baseline_workspace
    template = json.loads(record_path.with_name("manifest.json").read_bytes())
    first, second, normalize = request.param
    return _manifest_with_paths(template, (first, second), normalize=normalize)


def _unexpected_join(*args: object) -> None:
    pytest.fail("join must not run when a V precondition fails")


def test_verify_cli_with_colliding_saved_baseline(
    baseline_workspace: tuple[Path, Path, Path], collision_vector: dict,
) -> None:
    root, _, record_path = baseline_workspace
    _record_with_manifest(record_path, collision_vector)
    saved_bytes = tuple(path.read_bytes() for path in (record_path, record_path.with_name("manifest.json")))

    output = subprocess.run(
        [sys.executable, "-m", "apriv", "verify", "--root", str(root), "--baseline", str(record_path)],
        capture_output=True, timeout=30,
    )

    report = _assert_v_report(output.returncode, output.stdout, output.stderr, ["ambiguous"])
    assert report["baseline"]["validated"] is True
    assert report["evidence"]["baseline"]["manifest"] == collision_vector
    assert report["evidence"]["observed"]["manifest"]["entries"][1]["p"] == RELATIVE_PATH
    assert saved_bytes == tuple(path.read_bytes() for path in (record_path, record_path.with_name("manifest.json")))


@pytest.mark.parametrize("collision_side", ["both", "observed"])
def test_verify_fold_collision_vectors_block_join(
    collision_side: str,
    baseline_workspace: tuple[Path, Path, Path],
    collision_vector: dict,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _, record_path = baseline_workspace
    if collision_side == "both":
        baseline = collision_vector
    else:
        baseline = build_manifest(
            collision_vector["scope"], collision_vector["capture"],
            collision_vector["entries"][:1], collision_vector["provenance"],
        )
    _record_with_manifest(record_path, baseline)
    monkeypatch.setattr(verify, "capture_workspace", lambda *_: CaptureResult(collision_vector, (), 0, ()))
    monkeypatch.setattr(verify, "join_manifests", _unexpected_join)

    exit_code = main(["verify", "--root", str(root), "--baseline", str(record_path)])
    output = capsys.readouterr()
    report = _assert_v_report(exit_code, output.out, output.err, ["ambiguous"])
    assert report["evidence"]["baseline"]["manifest"] == baseline
    assert report["evidence"]["observed"]["manifest"] == collision_vector
    assert report["baseline"]["manifest_digest"] == manifest_digest(baseline)
    assert report["observed"]["manifest_digest"] == manifest_digest(collision_vector)


@pytest.mark.parametrize("arrangement", ["protected_outside", "protected_inside_separated"])
@pytest.mark.parametrize("v_gate", [False, True], ids=["joined", "v-gated"])
def test_verify_reports_protected_arrangement_as_a_declaration(
    arrangement: str, v_gate: bool,
    baseline_workspace: tuple[Path, Path, Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, file, record_path = baseline_workspace
    manifest_path = record_path.with_name("manifest.json")
    if v_gate:
        template = json.loads(manifest_path.read_bytes())
        _record_with_manifest(record_path, _manifest_with_paths(template, ("A.txt", "a.txt")))
        monkeypatch.setattr(verify, "join_manifests", _unexpected_join)
    else:
        file.write_bytes(AFTER)
    record = json.loads(record_path.read_bytes())
    record["integrity_arrangement"] = arrangement
    record_path.write_bytes(canonical_bytes(record))

    exit_code = main(["verify", "--root", str(root), "--baseline", str(record_path)])
    output = capsys.readouterr()
    if v_gate:
        report = _assert_v_report(exit_code, output.out, output.err, ["ambiguous"])
    else:
        assert exit_code == 2
        assert output.err == ""
        report = json.loads(output.out)
        assert report["comparison"] == {"performed": True, "outcome": "DIFFERENCES"}
        assert report["diagnostic_only"] is True
        assert report["result"] == "UNKNOWN"
        assert report["result_reasons"] == DEFAULT_REASONS
    baseline = report["baseline"]
    assert baseline["validated"] is True
    assert baseline["integrity_arrangement"] == arrangement
    assert baseline["integrity_arrangement_status"] == "declared_only"
    assert baseline["dimensions"]["integrity"] == "not_established"
    assert report["evidence"]["baseline"]["record"] == record
    assert any("lacks independently verified continuous protection" in note for note in report["limitations"])


def test_verify_capture_nfc_collision_remains_an_operational_failure(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    root, _, record_path = baseline_workspace
    baseline = json.loads(record_path.with_name("manifest.json").read_bytes())
    baseline = build_manifest(
        dict(baseline["scope"], normalize="nfc"), baseline["capture"], baseline["entries"], baseline["provenance"],
    )
    _record_with_manifest(record_path, baseline)
    (root / "a\u0301.txt").write_bytes(b"1")
    (root / "\u00e1.txt").write_bytes(b"2")

    assert main(["verify", "--root", str(root), "--baseline", str(record_path)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "ambiguous path collision" in output.err


@pytest.mark.parametrize(("defect", "reasons"), [
    pytest.param("root_hash", ["invalid_manifest"], id="F14-root-hash-tamper2.json"),
    ("root_hash_format", ["invalid_manifest"]),
    pytest.param("scope", ["invalid_manifest"], id="bad-scope.json"),
    ("duplicate_path", ["invalid_manifest"]),
    ("empty_entries", ["invalid_manifest"]),
    ("wrong_entry_type", ["invalid_manifest"]),
    ("malformed_json", ["invalid_manifest"]),
    ("invalid_utf8", ["invalid_manifest"]),
    ("schema", ["schema_mismatch"]),
    ("domain", ["schema_mismatch"]),
    ("hash_alg", ["invalid_manifest", "hash_algorithm"]),
    ("record_binding", ["invalid_manifest"]),
    pytest.param("record_fields", ["invalid_manifest"], id="record-corrupt2.json"),
    ("record_task_id", ["invalid_manifest"]),
    ("record_integrity_arrangement", ["invalid_manifest"]),
])
def test_verify_readable_baseline_defect_yields_v_report(
    defect: str, reasons: list[str],
    baseline_workspace: tuple[Path, Path, Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _, record_path = baseline_workspace
    manifest_path = record_path.with_name("manifest.json")
    candidate = json.loads(manifest_path.read_bytes())
    record = json.loads(record_path.read_bytes())
    original_manifest_digest = manifest_digest(candidate)
    original_scope = dict(candidate["scope"])
    if defect == "root_hash":
        candidate["root_hash"] = "sha256:" + "0" * 64
    elif defect == "root_hash_format":
        candidate["root_hash"] = "sha256:malformed"
    elif defect == "scope":
        del candidate["scope"]["case"]
    elif defect == "duplicate_path":
        candidate["entries"].insert(0, candidate["entries"][0])
    elif defect == "empty_entries":
        candidate["entries"] = []
    elif defect == "wrong_entry_type":
        candidate["entries"][0]["t"] = []
    elif defect == "schema":
        candidate["schema"] = "apriv-manifest/9.0"
    elif defect == "domain":
        candidate["domain"] = "other-domain"
    elif defect == "hash_alg":
        candidate["hash_alg"] = "sha512"
    elif defect == "record_binding":
        record["root_id"] = "other-record-root"
        record["integrity_arrangement"] = "protected_outside"
    elif defect == "record_fields":
        record["task_id"] = "task-first-fixture"
        del record["ignored_path_count"]
    elif defect == "record_task_id":
        record["task_id"] = 123
    elif defect == "record_integrity_arrangement":
        record["integrity_arrangement"] = "other-arrangement"

    if defect == "malformed_json":
        manifest_path.write_bytes(b"{\n")
        candidate = None
    elif defect == "invalid_utf8":
        manifest_path.write_bytes(b"\xff")
        candidate = None
    else:
        manifest_path.write_bytes(canonical_bytes(candidate))
    record_path.write_bytes(canonical_bytes(record))
    monkeypatch.setattr(verify, "capture_workspace", lambda *_: pytest.fail("invalid baseline was used as scope"))
    monkeypatch.setattr(verify, "join_manifests", _unexpected_join)

    exit_code = main(["verify", "--root", str(root), "--baseline", str(record_path)])
    output = capsys.readouterr()
    report = _assert_v_report(exit_code, output.out, output.err, reasons)
    reference = report["baseline"]
    assert reference["validated"] is False
    assert reference["integrity_arrangement"] is None
    assert reference["integrity_arrangement_status"] == "not_established"
    assert reference["baseline_id"] == record_path.parent.name
    assert reference["selected_by"] == "user"
    assert reference["task_id"] == ("task-first-fixture" if defect == "record_fields" else None)
    assert report["evidence"]["baseline"]["record"] == record
    assert report["evidence"]["baseline"]["manifest"] == candidate
    assert report["evidence"]["observed"] is None
    assert report["observed"] == UNAVAILABLE_MANIFEST_REFERENCE
    assert "No observed manifest was produced" in report["scope"]["coverage_note"]
    adapter_profile_note = "The saved baseline declares a schema or domain incompatible with the adapter's expected profile."
    assert (adapter_profile_note in report["limitations"]) == (defect in ("schema", "domain"))

    if defect in ("record_fields", "record_task_id", "record_integrity_arrangement"):
        assert reference["record_digest"] is None
        assert any("Saved baseline record validation failed" in note for note in report["limitations"])
    else:
        assert reference["record_digest"] == {"value": sha256_prefixed(canonical_bytes(record)), "held_at": "report"}
    expected_digest = original_manifest_digest if defect.startswith("record_") else None
    assert reference["manifest_id"] == reference["manifest_digest"] == expected_digest
    if candidate is None or defect in ("schema", "domain", "root_hash_format"):
        assert reference["root_hash"] is None
    else:
        assert reference["root_hash"] == candidate["root_hash"]
    if candidate is None or defect in ("schema", "domain", "scope"):
        assert reference["scope_hash"] is None
        _assert_report_scope(report, None)
        assert "No valid scope is available" in report["scope"]["coverage_note"]
    else:
        assert reference["scope_hash"] == sha256_prefixed(canonical_bytes(original_scope))
        _assert_report_scope(report, original_scope)
        assert "uses the baseline scope" in report["scope"]["coverage_note"]
    if defect == "root_hash":
        assert any("root_hash mismatch" in note for note in report["limitations"])
    if defect == "scope":
        assert any("scope fields do not match" in note for note in report["limitations"])


@pytest.mark.parametrize(("defect", "reasons"), [
    pytest.param("scope", ["scope_mismatch"], id="F13-scope-mismatch"),
    ("root", ["root_mismatch", "scope_mismatch"]),
    ("root_and_invalid_scope", ["invalid_manifest", "root_mismatch"]),
    ("schema", ["schema_mismatch"]),
    ("domain", ["schema_mismatch"]),
    ("foreign_domain_without_schema", ["invalid_manifest", "schema_mismatch"]),
    ("hash_alg", ["invalid_manifest", "hash_algorithm"]),
    ("hash_alg_and_root_hash", ["invalid_manifest", "hash_algorithm"]),
    ("invalid", ["invalid_manifest"]),
    ("combined", ["invalid_manifest", "root_mismatch", "hash_algorithm", "scope_mismatch", "ambiguous"]),
])
def test_verify_comparison_preconditions_are_collected_before_join(
    defect: str, reasons: list[str],
    baseline_workspace: tuple[Path, Path, Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _, record_path = baseline_workspace
    baseline = json.loads(record_path.with_name("manifest.json").read_bytes())
    scope = dict(baseline["scope"])
    if defect == "scope":
        scope["ignore"] = ["*.tmp"]
    if defect in ("root", "root_and_invalid_scope", "combined"):
        scope["root_id"] = "different-root"
    foreign = defect in ("schema", "domain", "foreign_domain_without_schema")
    if foreign:
        scope.update(root_id="foreign-root", recovery_point_id="foreign-point", ignore=["*.foreign"])
    if defect == "combined" or foreign:
        entries = [
            {"p": "A.txt", "t": "f", "s": 1, "h": sha256_prefixed(b"a")},
            {"p": "a.txt", "t": "f", "s": 1, "obs": "denied"},
        ]
        issues = (CollectionIssue("a.txt", "denied", "vector observation"),)
    else:
        entries = [dict(entry) for entry in baseline["entries"]]
        issues = ()
    observed = build_manifest(scope, baseline["capture"], entries, baseline["provenance"])
    if foreign:
        observed["entries"].insert(0, dict(observed["entries"][0]))
        if defect == "schema":
            observed["schema"] = "apriv-manifest/9.0"
        else:
            observed["domain"] = "other-domain"
        if defect == "foreign_domain_without_schema":
            del observed["schema"]
    if defect == "root_and_invalid_scope":
        del observed["scope"]["case"]
    if defect in ("hash_alg", "hash_alg_and_root_hash", "combined"):
        observed["hash_alg"] = "sha512"
    if defect == "hash_alg_and_root_hash":
        observed["root_hash"] = "sha256:" + "0" * 64
    if defect in ("invalid", "combined"):
        observed["entries"][0]["unknown"] = True
    monkeypatch.setattr(verify, "capture_workspace", lambda *_: CaptureResult(observed, issues, 0, ()))
    monkeypatch.setattr(verify, "join_manifests", _unexpected_join)

    exit_code = main(["verify", "--root", str(root), "--baseline", str(record_path)])
    output = capsys.readouterr()
    report = _assert_v_report(exit_code, output.out, output.err, reasons)
    assert report["baseline"]["validated"] is True
    assert report["baseline"]["manifest_digest"] == manifest_digest(baseline)
    assert report["evidence"]["observed"]["status"] == "observed"
    assert report["evidence"]["observed"]["manifest"] == observed
    assert report["evidence"]["observed"]["collection_issues"] == [issue.as_dict() for issue in issues]
    assert not any("adapter's expected profile" in note for note in report["limitations"])
    if foreign:
        assert report["observed"] == UNAVAILABLE_MANIFEST_REFERENCE
    if foreign or defect == "root_and_invalid_scope":
        assert report["observed"]["scope_hash"] is None
        _assert_report_scope(report, baseline["scope"])
        assert "uses the baseline scope" in report["scope"]["coverage_note"]
    else:
        assert report["observed"]["scope_hash"] == sha256_prefixed(canonical_bytes(observed["scope"]))
        _assert_report_scope(report, observed["scope"])
    if defect in ("hash_alg", "hash_alg_and_root_hash"):
        assert report["observed"]["manifest_id"] is None
        assert report["observed"]["manifest_digest"] is None
        assert report["observed"]["root_hash"] == observed["root_hash"]
        assert any("only sha256 is supported" in note for note in report["limitations"])
        assert not any("root_hash mismatch" in note for note in report["limitations"])


@pytest.mark.parametrize("side", ["baseline", "observed"])
@pytest.mark.parametrize(("paths", "normalize", "missing", "reasons"), [
    pytest.param(("A.txt", "a.txt"), "none", "schema", ["invalid_manifest", "ambiguous"], id="missing-schema"),
    pytest.param(("A.txt", "a.txt"), "none", "recovery_point_id", ["invalid_manifest", "ambiguous"],
                 id="missing-unrelated-scope-field"),
    pytest.param(("a\u0301.txt", "\u00e1.txt"), "nfc", "case", ["invalid_manifest", "ambiguous"],
                 id="missing-case-with-nfc"),
    pytest.param(("A.txt", "a.txt"), "none", "normalize", ["invalid_manifest", "ambiguous"],
                 id="missing-normalize-with-casefold"),
    pytest.param(("A.txt", "a.txt"), "none", "case", ["invalid_manifest"], id="missing-only-applicable-fold"),
])
def test_verify_collects_collisions_with_incomplete_fields(
    side: str, paths: tuple[str, str], normalize: str, missing: str, reasons: list[str],
    baseline_workspace: tuple[Path, Path, Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _, record_path = baseline_workspace
    manifest_path = record_path.with_name("manifest.json")
    template = json.loads(manifest_path.read_bytes())
    candidate = _manifest_with_paths(template, paths, normalize=normalize)
    if missing == "schema":
        del candidate[missing]
    else:
        del candidate["scope"][missing]

    if side == "baseline":
        manifest_path.write_bytes(canonical_bytes(candidate))
        monkeypatch.setattr(verify, "capture_workspace", lambda *_: pytest.fail("invalid baseline was used as scope"))
    else:
        monkeypatch.setattr(verify, "capture_workspace", lambda *_: CaptureResult(candidate, (), 0, ()))
    monkeypatch.setattr(verify, "join_manifests", _unexpected_join)

    exit_code = main(["verify", "--root", str(root), "--baseline", str(record_path)])
    output = capsys.readouterr()
    report = _assert_v_report(exit_code, output.out, output.err, reasons)
    assert report["evidence"][side]["manifest"] == candidate
    assert report[side]["scope_hash"] is None
    assert report[side]["manifest_digest"] is None
