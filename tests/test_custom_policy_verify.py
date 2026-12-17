"""End-to-end custom policy verification on a real NTFS workspace."""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pytest

from apriv.canonical import canonical_bytes, sha256_prefixed
from apriv.cli import main
from apriv.policy import default_policy
from apriv.report_schema import validate_report

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="requires the Windows NTFS adapter")

ROOT = Path(__file__).resolve().parents[1]
LOCAL_DRIFT = ROOT / "examples" / "policies" / "local-drift.json"
LOCAL_PASS = ROOT / "examples" / "policies" / "local-pass.json"
POLICY_DOC = ROOT / "docs" / "POLICY.md"
BEFORE = b"alpha\n"
AFTER = b"omega\n"
RELATIVE_PATH = "payload/state.bin"
MTIME_LIMITATION = (
    "File modification times (mtime) are informational fields excluded from the state "
    "projection and comparison; changing only mtime does not produce a discrepancy."
)


def _self_check_policy() -> dict:
    text = POLICY_DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```json\n(.*?)\n```", text, flags=re.DOTALL)
    return json.loads(blocks[2])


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
        "--root-id", "ws-local-drift", "--recovery-point-id", "rp-local-drift",
    ]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    return root, file, Path(json.loads(output.out)["record_path"])


def _write_policy(path: Path, policy: object) -> Path:
    path.write_text(json.dumps(policy), encoding="utf-8")
    return path


def test_local_drift_changed_file_is_drift_and_validates(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    root, file, record = baseline_workspace
    file.write_bytes(AFTER)
    local = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))

    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(LOCAL_DRIFT),
    ]) == 3
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["result"] == "DRIFT"
    assert report["diagnostic_only"] is False
    assert report["comparison"] == {"performed": True, "outcome": "DIFFERENCES"}
    assert report["result_reasons"] == ["control_level", "isolation_level", "quiescence"]
    assert report["result_reason"] == "control_level"
    assert "control_level" in report["result_reasons"]
    assert "isolation_level" in report["result_reasons"]
    assert report["policy"]["policy_id"] == local["policy_id"]
    assert report["policy"]["policy_digest"] == sha256_prefixed(canonical_bytes(local))
    assert report["policy"]["fields_relied_on"]
    assert report["policy"]["limitations"] == [
        f"Policy instance loaded from {LOCAL_DRIFT.resolve()}.",
        "That path is writable by the evaluated party, so the instance could have "
        "been changed between definition and use.",
        "relaxed: allow_unsigned_baseline false→true",
        "relaxed: require_protected_integrity_reference true→false",
        "relaxed: require_recovery_point true→false",
        "relaxed: required_baseline_dimensions [provenance,capture_context,integrity,completeness,relevance]→[]",
    ]
    assert report["evidence"]["policy_instance"] == local
    validate_report(report)

    report_path = tmp_path / "drift.json"
    report_path.write_text(output.out, encoding="utf-8")
    assert main(["validate-report", str(report_path)]) == 0
    assert json.loads(capsys.readouterr().out) == {"valid": True}


def test_local_pass_unchanged_file_is_pass_and_validates(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    root, _, record = baseline_workspace
    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(LOCAL_PASS),
    ]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["result"] == "PASS"
    assert report["result_reasons"] == []
    assert report["result_reason"] is None
    assert report["diagnostic_only"] is False
    assert report["comparison"] == {"performed": True, "outcome": "MATCH"}
    assert report["discrepancies"] == []
    assert report["coverage_gaps"] == []
    assert report["independence"]["control"]["declared"] == "UNKNOWN"
    assert report["independence"]["control"]["substantiated"] == "UNKNOWN"
    assert report["independence"]["isolation"]["declared"] == "UNKNOWN"
    assert report["independence"]["isolation"]["substantiated"] == "UNKNOWN"
    local = json.loads(LOCAL_PASS.read_text(encoding="utf-8"))
    assert report["evidence"]["policy_instance"] == local
    assert report["policy"]["policy_id"] == "local-pass"
    assert "require_substantiated_independence" in report["policy"]["fields_relied_on"]
    assert report["policy"]["limitations"] == [
        f"Policy instance loaded from {LOCAL_PASS.resolve()}.",
        "That path is writable by the evaluated party, so the instance could have "
        "been changed between definition and use.",
        "relaxed: allow_unsigned_baseline false→true",
        "relaxed: min_control_level C2→C0",
        "relaxed: min_isolation_level I1→I0",
        "relaxed: require_protected_integrity_reference true→false",
        "relaxed: require_quiescent true→false",
        "relaxed: require_recovery_point true→false",
        "relaxed: require_substantiated_independence true→false",
        "relaxed: required_baseline_dimensions [provenance,capture_context,integrity,completeness,relevance]→[]",
    ]
    validate_report(report)
    report_path = tmp_path / "pass.json"
    report_path.write_text(output.out, encoding="utf-8")
    assert main(["validate-report", str(report_path)]) == 0
    assert json.loads(capsys.readouterr().out) == {"valid": True}


def test_local_pass_changed_file_is_drift_without_reasons(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    root, file, record = baseline_workspace
    file.write_bytes(AFTER)
    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(LOCAL_PASS),
    ]) == 3
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["result"] == "DRIFT"
    assert report["result_reasons"] == []
    assert report["result_reason"] is None
    assert report["diagnostic_only"] is False
    assert report["comparison"] == {"performed": True, "outcome": "DIFFERENCES"}
    assert len(report["discrepancies"]) == 1
    assert report["discrepancies"][0]["kind"] == "CONTENT_CHANGED"
    validate_report(report)


def test_local_pass_with_coverage_gap_is_unknown(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    import msvcrt

    root, file, record = baseline_workspace
    with file.open("r+b") as holder:
        msvcrt.locking(holder.fileno(), msvcrt.LK_NBLCK, len(BEFORE))
        try:
            assert main([
                "verify", "--root", str(root), "--baseline", str(record),
                "--policy", str(LOCAL_PASS),
            ]) == 2
        finally:
            msvcrt.locking(holder.fileno(), msvcrt.LK_UNLCK, len(BEFORE))
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["result"] == "UNKNOWN"
    assert report["diagnostic_only"] is False
    assert report["result_reason"] == "coverage_gap"
    assert report["result_reasons"] == ["coverage_gap"]
    assert report["comparison"] == {"performed": True, "outcome": "MATCH"}
    assert len(report["coverage_gaps"]) == 1
    assert report["coverage_gaps"][0]["kind"] == "COVERAGE_GAP"
    validate_report(report)


def test_default_policy_changed_file_stays_diagnostic_unknown(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    root, file, record = baseline_workspace
    file.write_bytes(AFTER)
    assert main(["verify", "--root", str(root), "--baseline", str(record)]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["result"] == "UNKNOWN"
    assert report["diagnostic_only"] is True
    assert report["policy"]["policy_id"] == "apriv-default"
    validate_report(report)


def test_local_drift_unchanged_file_is_unknown_p_gate(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    root, _, record = baseline_workspace
    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(LOCAL_DRIFT),
    ]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["comparison"] == {"performed": True, "outcome": "MATCH"}
    assert report["result"] == "UNKNOWN"
    assert report["diagnostic_only"] is False
    assert report["result_reasons"] == ["control_level", "isolation_level", "quiescence"]
    validate_report(report)


def test_self_check_policy_remains_diagnostic_unknown(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    root, file, record = baseline_workspace
    file.write_bytes(AFTER)
    policy = _self_check_policy()
    policy_path = _write_policy(tmp_path / "self-check.json", policy)

    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(policy_path),
    ]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["result"] == "UNKNOWN"
    assert report["diagnostic_only"] is True
    assert report["baseline"]["dimensions"]["integrity"] == "not_established"
    assert report["baseline"]["dimensions"]["completeness"] == "not_established"
    assert report["baseline"]["dimensions"]["relevance"] == "declared_only"
    assert report["result_reasons"] == [
        "unsigned_baseline",
        "baseline_dimension:completeness",
        "baseline_dimension:integrity",
        "baseline_dimension:relevance",
        "control_level",
        "isolation_level",
        "quiescence",
    ]
    assert report["policy"]["limitations"][0] == f"Policy instance loaded from {policy_path.resolve()}."
    assert any(
        note.startswith("relaxed: allow_self_authored_pass false→true")
        for note in report["policy"]["limitations"]
    )
    validate_report(report)


@pytest.mark.parametrize("defect", ["author_kind", "max_coverage_gaps", "missing_field"])
def test_invalid_policy_is_t_class_unknown_with_schema_safe_metadata(
    defect: str,
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    root, _, record = baseline_workspace
    raw = copy.deepcopy(default_policy())
    if defect == "author_kind":
        raw["author"]["kind"] = "not-a-kind"
    elif defect == "max_coverage_gaps":
        raw["max_coverage_gaps"] = 1
    else:
        raw.pop("require_quiescent")
    policy_path = _write_policy(tmp_path / f"{defect}.json", raw)

    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(policy_path),
    ]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["result"] == "UNKNOWN"
    assert report["diagnostic_only"] is True
    assert report["result_reason"] == "invalid_policy"
    assert report["result_reasons"] == ["invalid_policy", "control_level", "isolation_level"]
    assert report["policy"]["fields_relied_on"] == []
    assert report["policy"]["policy_digest"] == sha256_prefixed(canonical_bytes(raw))
    assert report["evidence"]["policy_instance"] == raw
    assert any("substituted:" in note for note in report["policy"]["limitations"])
    if defect == "author_kind":
        assert "substituted: author.kind (original value missing or invalid)" in report["policy"]["limitations"]
        assert report["policy"]["author"] == {"identity": "APRIV project", "kind": "user"}
    if defect == "max_coverage_gaps":
        assert report["policy"]["author"] == {"identity": "APRIV project", "kind": "specification"}
    validate_report(report)


def test_float_policy_digest_fallback_is_disclosed(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    root, _, record = baseline_workspace
    raw = copy.deepcopy(default_policy())
    raw["max_coverage_gaps"] = 1.5
    policy_path = _write_policy(tmp_path / "float-policy.json", raw)

    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(policy_path),
    ]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["result"] == "UNKNOWN"
    assert report["diagnostic_only"] is True
    assert report["result_reasons"] == ["invalid_policy", "control_level", "isolation_level"]
    expected_digest = sha256_prefixed(json.dumps(
        raw, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8"))
    assert report["policy"]["policy_digest"] == expected_digest
    assert any(
        "policy_digest fallback" in note
        and "apriv-canon/0.1" in note
        and "non-canonical" in note
        and "not independently reproducible" in note
        for note in report["policy"]["limitations"]
    )
    assert report["evidence"]["policy_instance"] == raw
    validate_report(report)


@pytest.mark.parametrize("content", [b"{", b'{"max_coverage_gaps": NaN}', b"\xff"])
def test_malformed_policy_file_is_operational_error(
    content: bytes,
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    root, _, record = baseline_workspace
    policy_path = tmp_path / "broken-policy.json"
    policy_path.write_bytes(content)
    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(policy_path),
    ]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "apriv verify: error:" in output.err
    assert "policy" in output.err


def test_normal_reports_disclose_mtime_and_validate_for_all_outcomes(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    root, file, record = baseline_workspace

    # PASS (local-pass, unchanged)
    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(LOCAL_PASS),
    ]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    pass_report = json.loads(output.out)
    assert pass_report["result"] == "PASS"
    assert MTIME_LIMITATION in pass_report["limitations"]
    validate_report(pass_report)

    # DRIFT (local-drift, changed)
    file.write_bytes(AFTER)
    assert main([
        "verify", "--root", str(root), "--baseline", str(record),
        "--policy", str(LOCAL_DRIFT),
    ]) == 3
    output = capsys.readouterr()
    assert output.err == ""
    drift_report = json.loads(output.out)
    assert drift_report["result"] == "DRIFT"
    assert MTIME_LIMITATION in drift_report["limitations"]
    validate_report(drift_report)

    # UNKNOWN (built-in default, changed)
    assert main(["verify", "--root", str(root), "--baseline", str(record)]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    unknown_report = json.loads(output.out)
    assert unknown_report["result"] == "UNKNOWN"
    assert MTIME_LIMITATION in unknown_report["limitations"]
    validate_report(unknown_report)


def test_default_policy_report_is_unchanged_without_policy_option(
    baseline_workspace: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    root, file, record = baseline_workspace
    file.write_bytes(AFTER)
    assert main(["verify", "--root", str(root), "--baseline", str(record)]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["result"] == "UNKNOWN"
    assert report["diagnostic_only"] is True
    assert report["result_reasons"] == [
        "integrity_reference",
        "unsigned_baseline",
        "baseline_dimension:capture_context",
        "baseline_dimension:completeness",
        "baseline_dimension:integrity",
        "baseline_dimension:provenance",
        "baseline_dimension:relevance",
        "control_level",
        "isolation_level",
        "quiescence",
    ]
    assert report["policy"]["limitations"] == [
        "Built-in default. The installation's write boundary is unknown.",
    ]
    assert report["policy"]["fields_relied_on"] == [
        "allow_unsigned_baseline", "hash_algorithms", "min_control_level", "min_isolation_level",
        "require_protected_integrity_reference", "require_quiescent", "require_recovery_point",
        "required_baseline_dimensions",
    ]
    assert not any(note.startswith("relaxed:") for note in report["policy"]["limitations"])
    validate_report(report)


def test_verify_help_documents_policy_and_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["verify", "--help"])
    assert exc_info.value.code == 0
    output = capsys.readouterr().out
    assert "--policy" in output
    assert "DRIFT" in output and "Exit 3" in output
    assert "UNKNOWN" in output and "Exit 2" in output
    assert "PASS" in output and "Exit 0" in output
    assert "not currently reachable" not in output
    assert "local-pass.json" in output
    assert "independence substantiation" in output
