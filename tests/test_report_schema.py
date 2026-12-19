"""Machine validation of the apriv-report/0.1 contract."""

from __future__ import annotations

import copy
import json
import sys
from importlib import resources
from pathlib import Path
from typing import Any, Callable

import pytest

from apriv import report_schema
from apriv.canonical import canonical_bytes, sha256_prefixed
from apriv.cli import main
from apriv.manifest import build_manifest, manifest_digest, scope_hash
from apriv.report_schema import (
    ReportSchemaError,
    load_schema,
    report_errors,
    validate_report,
)

requires_windows = pytest.mark.skipif(sys.platform != "win32", reason="requires the Windows NTFS adapter")

DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64
REASONS = [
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


def _file_entry(path: str, *, content_digest: str = DIGEST_A, size: int = 1) -> dict[str, Any]:
    return {"p": path, "t": "f", "s": size, "h": content_digest}


def _difference_record(
    kind: str = "CONTENT_CHANGED",
    *,
    baseline: dict[str, Any] | None = None,
    observed: dict[str, Any] | None = None,
    path: str = "payload/state.bin",
) -> dict[str, Any]:
    return {
        "p": path,
        "kind": kind,
        "baseline": baseline,
        "observed": observed,
    }


def _base_report() -> dict[str, Any]:
    """A valid diagnostic MATCH report matching the current report shape."""
    file_entry = _file_entry("payload/state.bin")
    manifest = build_manifest(
        {
            "root_id": "ws-fixture",
            "recovery_point_id": "rp-fixture",
            "expect_empty_root": False,
            "follow_symlinks": False,
            "case": "sensitive",
            "normalize": "none",
            "ignore": [],
            "ignore_mode": "glob-v1",
        },
        {
            "started_at": "2026-01-01T00:00:00Z",
            "finished_at": "2026-01-01T00:00:01Z",
            "time_source": {
                "kind": "local",
                "identity": "Windows system clock",
                "resolution": "1us",
                "deviation": "not measured",
            },
            "quiescence": "UNKNOWN",
            "adapter": "apriv-fs-adapter",
            "adapter_version": "0.1.0",
        },
        [file_entry],
        {
            "provider": "fixture",
            "identity": "fixture",
            "policy_id": "apriv-default",
        },
    )
    manifest_digest_value = manifest_digest(manifest)
    manifest_scope_hash = scope_hash(manifest["scope"])
    record = {
        "schema": "apriv-baseline-record/0.1",
        "baseline_id": "bl-fixture",
        "task_id": None,
        "root_id": "ws-fixture",
        "manifest_path": "manifest.json",
        "capture_completed_at": "2026-01-01T00:00:01Z",
        "recovery_point_id": "rp-fixture",
        "root_hash": manifest["root_hash"],
        "manifest_digest": manifest_digest_value,
        "creation_status": "created",
        "trust_status": "not_evaluated",
        "integrity_arrangement": "unprotected",
        "coverage_gaps": [],
        "ignored_path_count": 0,
        "ignore_digest": sha256_prefixed(canonical_bytes([])),
        "limitations": ["Synthetic fixture report."],
    }
    record_digest = sha256_prefixed(canonical_bytes(record))
    return {
        "report_schema": "apriv-report/0.1",
        "report_id": "vr-fixture",
        "apriv_version": "0.1.0",
        "adapter": {"name": "apriv-fs-adapter", "version": "0.1.0"},
        "started_at": "2026-01-01T00:00:00Z",
        "finished_at": "2026-01-01T00:00:01Z",
        "time_source": {
            "kind": "local",
            "identity": "Windows system clock",
            "resolution": "1us",
            "deviation": "not measured",
            "trust_boundary": "unknown",
        },
        "scope": {
            "root_id": "ws-fixture",
            "recovery_point_id": "rp-fixture",
            "include": None,
            "exclude": [],
            "coverage_note": "synthetic fixture",
        },
        "invariant_set": {"applied": "domain_default", "explicit": False},
        "independence": {
            "control": {
                "declared": "UNKNOWN",
                "substantiated": "UNKNOWN",
                "invocation_component": "apriv-cli",
                "trigger_component": None,
                "trigger_identity": None,
                "limitations": ["The triggering component and identity are unverified."],
            },
            "isolation": {
                "declared": "UNKNOWN",
                "substantiated": "UNKNOWN",
                "separate_process": None,
                "shared_failure_domains": None,
            },
            "evaluated_party_write_paths": [
                "baseline store unknown",
                "evidence store unknown",
                "report destination unknown",
            ],
        },
        "policy": {
            "policy_id": "apriv-default",
            "version": "0.1.0",
            "policy_digest": DIGEST_B,
            "author": {"identity": "APRIV project", "kind": "specification"},
            "author_relation": "outside_evaluated",
            "fields_relied_on": ["min_control_level", "min_isolation_level"],
            "limitations": ["Built-in default."],
        },
        "baseline": {
            "baseline_id": "bl-fixture",
            "task_id": None,
            "selected_by": "user",
            "manifest_id": manifest_digest_value,
            "root_hash": manifest["root_hash"],
            "manifest_digest": manifest_digest_value,
            "scope_hash": manifest_scope_hash,
            "validated": True,
            "record_digest": {"value": record_digest, "held_at": "report"},
            "dimensions": {
                "provenance": "declared_only",
                "capture_context": "declared_only",
                "integrity": "not_established",
                "completeness": "not_established",
                "relevance": "declared_only",
                "isolation": "not_required",
                "freshness": "not_required",
            },
            "integrity_arrangement": "unprotected",
            "integrity_arrangement_status": "declared_only",
        },
        "observed": {
            "manifest_id": manifest_digest_value,
            "root_hash": manifest["root_hash"],
            "manifest_digest": manifest_digest_value,
            "scope_hash": manifest_scope_hash,
        },
        "evidence": {
            "baseline": {
                "status": "observed",
                "record": record,
                "manifest": manifest,
            },
            "observed": {
                "status": "observed",
                "manifest": manifest,
                "collection_issues": [],
            },
            "policy_instance": {"schema": "apriv-policy/0.1"},
        },
        "comparison": {"performed": True, "outcome": "MATCH"},
        "discrepancies": [],
        "coverage_gaps": [],
        "diagnostic_only": True,
        "metadata_shortcut": {
            "used": False,
            "declared_assumption": None,
            "measured_false_negative": None,
        },
        "limitations": ["Synthetic fixture report."],
        "result": "UNKNOWN",
        "result_reason": REASONS[0],
        "result_reasons": list(REASONS),
    }


def _valid_pass_report() -> dict[str, Any]:
    report = _base_report()
    report["baseline"]["dimensions"].update({
        "provenance": "established",
        "capture_context": "established",
        "integrity": "established",
        "completeness": "established",
        "relevance": "established",
        "isolation": "not_required",
        "freshness": "not_required",
    })
    report["independence"]["control"].update({
        "declared": "C2",
        "substantiated": "C2",
        "trigger_component": "apriv-host",
        "trigger_identity": "host-operator",
        "limitations": [],
    })
    report["independence"]["isolation"].update({
        "declared": "I1",
        "substantiated": "I1",
        "separate_process": True,
        "shared_failure_domains": ["kernel", "host"],
    })
    report["baseline"]["integrity_arrangement"] = "protected_outside"
    report["comparison"] = {"performed": True, "outcome": "MATCH"}
    report["discrepancies"] = []
    report["coverage_gaps"] = []
    report["diagnostic_only"] = False
    report["result"] = "PASS"
    report["result_reason"] = None
    report["result_reasons"] = []
    return report


def _valid_drift_report(*, coverage_gap: bool = False) -> dict[str, Any]:
    report = _base_report()
    left = _file_entry("payload/state.bin", content_digest=DIGEST_A)
    right = _file_entry("payload/state.bin", content_digest=DIGEST_B)
    report["comparison"] = {"performed": True, "outcome": "DIFFERENCES"}
    report["discrepancies"] = [_difference_record("CONTENT_CHANGED", baseline=left, observed=right)]
    if coverage_gap:
        gap_entry = {"p": "payload/state.bin", "t": "f", "s": 1, "obs": "io_error"}
        report["coverage_gaps"] = [
            _difference_record("COVERAGE_GAP", baseline=left, observed=gap_entry),
        ]
        report["result_reasons"] = ["coverage_gap"]
        report["result_reason"] = "coverage_gap"
    else:
        report["coverage_gaps"] = []
        report["result_reasons"] = []
        report["result_reason"] = None
    report["diagnostic_only"] = False
    report["result"] = "DRIFT"
    return report


def _valid_drift_with_p_reasons() -> dict[str, Any]:
    report = _valid_drift_report()
    report["result_reasons"] = ["control_level", "isolation_level"]
    report["result_reason"] = "control_level"
    return report


def test_schema_file_is_loadable_json_schema() -> None:
    schema = load_schema()
    resource = resources.files("apriv").joinpath("apriv-report-0.1.schema.json")
    assert resource.is_file()
    assert json.loads(resource.read_text(encoding="utf-8")) == schema
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["properties"]["report_schema"]["const"] == "apriv-report/0.1"


@pytest.mark.parametrize(("keyword", "value"), [
    ("contains", {"const": "x"}),
    ("dependentRequired", {"report_id": ["result"]}),
])
def test_unsupported_schema_keywords_fail_closed(
    keyword: str,
    value: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    schema = copy.deepcopy(load_schema())
    schema["properties"]["adapter"][keyword] = value
    with pytest.raises(ReportSchemaError, match=keyword):
        report_schema.validate_schema_document(schema)
    monkeypatch.setattr(report_schema, "load_schema", lambda: schema)
    with pytest.raises(ReportSchemaError, match=keyword):
        report_errors(_base_report())
    with pytest.raises(ReportSchemaError, match=keyword):
        validate_report(_base_report())


@pytest.mark.parametrize("keyword", ["contains", "dependentRequired"])
def test_load_schema_rejects_unsupported_keywords(
    keyword: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    schema = copy.deepcopy(load_schema())
    schema[keyword] = {}

    class _SchemaResource:
        def joinpath(self, name: str) -> "_SchemaResource":
            return self

        def read_text(self, encoding: str) -> str:
            return json.dumps(schema)

    monkeypatch.setattr(
        report_schema.resources, "files", lambda package: _SchemaResource()
    )
    report_schema.load_schema.cache_clear()
    try:
        with pytest.raises(ReportSchemaError, match=keyword):
            report_schema.load_schema()
    finally:
        report_schema.load_schema.cache_clear()


def test_validate_report_cli_accepts_valid_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "report.json"
    path.write_text(json.dumps(_base_report()), encoding="utf-8")
    assert main(["validate-report", str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out) == {"valid": True}


def test_validate_report_cli_rejects_invalid_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    report = _base_report()
    report["report_schema"] = "apriv-report/9.0"
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    assert main(["validate-report", str(path)]) == 2
    captured = capsys.readouterr()
    assert captured.err == ""
    payload = json.loads(captured.out)
    assert payload["valid"] is False
    assert isinstance(payload["errors"], list) and payload["errors"]
    assert any("report_schema" in error for error in payload["errors"])


def test_validate_report_cli_operational_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    missing = tmp_path / "missing.json"
    assert main(["validate-report", str(missing)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "apriv validate-report: error:" in captured.err

    broken = tmp_path / "broken.json"
    broken.write_bytes(b"{")
    assert main(["validate-report", str(broken)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "apriv validate-report: error:" in captured.err

    non_utf8 = tmp_path / "non-utf8.json"
    non_utf8.write_bytes(b"\xff")
    assert main(["validate-report", str(non_utf8)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "apriv validate-report: error:" in captured.err

    non_json_constant = tmp_path / "nan.json"
    non_json_constant.write_text('{"valid": NaN}', encoding="utf-8")
    assert main(["validate-report", str(non_json_constant)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "apriv validate-report: error:" in captured.err


def test_validate_report_help_documents_output_and_exit_codes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["validate-report", "--help"])
    assert exc_info.value.code == 0
    output = capsys.readouterr().out
    assert "REPORT" in output
    assert "valid" in output
    assert "errors" in output
    assert "Exit 0" in output
    assert "Exit 1" in output
    assert "Exit 2" in output


def test_synthetic_unknown_report_is_valid() -> None:
    validate_report(_base_report())
    assert report_errors(_base_report()) == []


@pytest.mark.parametrize("report", [
    pytest.param(_valid_pass_report(), id="PASS"),
    pytest.param(_valid_drift_report(), id="DRIFT-empty-reasons"),
    pytest.param(_valid_drift_report(coverage_gap=True), id="DRIFT-with-gap-reason"),
    pytest.param(_valid_drift_with_p_reasons(), id="DRIFT-with-P-reasons"),
])
def test_valid_pass_and_drift_reports_are_accepted(report: dict[str, Any]) -> None:
    validate_report(report)


def test_match_with_p_reason_and_no_t_reason_stays_unknown() -> None:
    report = _base_report()
    report["diagnostic_only"] = False
    report["result_reasons"] = ["control_level"]
    report["result_reason"] = "control_level"
    validate_report(report)


def test_match_with_coverage_gap_and_no_t_reason_stays_unknown() -> None:
    report = _base_report()
    report["diagnostic_only"] = False
    left = _file_entry("payload/state.bin")
    gap_entry = {"p": "payload/state.bin", "t": "f", "s": 1, "obs": "io_error"}
    report["coverage_gaps"] = [
        _difference_record("COVERAGE_GAP", baseline=left, observed=gap_entry),
    ]
    report["result_reasons"] = ["coverage_gap"]
    report["result_reason"] = "coverage_gap"
    validate_report(report)


def test_differences_without_t_reason_must_be_drift() -> None:
    report = _valid_drift_report()
    report["result"] = "UNKNOWN"
    report["result_reasons"] = ["control_level"]
    report["result_reason"] = "control_level"
    with pytest.raises(ReportSchemaError):
        validate_report(report)
    assert report_errors(report)


def test_differences_with_gap_without_t_reason_must_be_drift() -> None:
    report = _valid_drift_report(coverage_gap=True)
    report["result"] = "UNKNOWN"
    with pytest.raises(ReportSchemaError):
        validate_report(report)
    assert report_errors(report)


def test_evidence_unknown_fields_and_policy_instance_stay_open() -> None:
    report = _base_report()
    report["evidence"]["policy_instance"] = {"undeclared_future_field": [1, 2, 3]}
    report["evidence"]["extra_future_field"] = "allowed"
    validate_report(report)
    report["evidence"]["policy_instance"] = ["unconstrained"]
    validate_report(report)

    report = _base_report()
    report["evidence"]["baseline"]["manifest"] = {"unvalidated": True}
    with pytest.raises(ReportSchemaError, match="/evidence/baseline/manifest"):
        validate_report(report)

    report = _base_report()
    report["evidence"]["baseline"]["record"] = {"arbitrary": "record body"}
    with pytest.raises(ReportSchemaError, match="/evidence/baseline/record"):
        validate_report(report)


def test_baseline_manifest_type_rules_and_validated_requires_manifest() -> None:
    report = _base_report()
    report["baseline"].update(
        validated=False,
        manifest_id=None,
        manifest_digest=None,
        root_hash=None,
        scope_hash=None,
        record_digest=None,
    )
    report["evidence"]["baseline"]["manifest"] = None
    validate_report(report)
    for invalid in ([], 7, "manifest"):
        report = _base_report()
        report["baseline"].update(
            validated=False,
            manifest_id=None,
            manifest_digest=None,
            root_hash=None,
            scope_hash=None,
            record_digest=None,
        )
        report["evidence"]["baseline"]["manifest"] = invalid
        with pytest.raises(ReportSchemaError):
            validate_report(report)

    report = _base_report()
    report["evidence"]["baseline"]["manifest"] = None
    with pytest.raises(ReportSchemaError, match="/evidence/baseline/manifest"):
        validate_report(report)


def test_observed_manifest_requires_object() -> None:
    for invalid in (7, [], "manifest", None):
        report = _base_report()
        report["evidence"]["observed"]["manifest"] = invalid
        with pytest.raises(ReportSchemaError):
            validate_report(report)


def test_baseline_record_remains_object() -> None:
    report = _base_report()
    report["evidence"]["baseline"]["record"] = []
    with pytest.raises(ReportSchemaError):
        validate_report(report)


@pytest.mark.parametrize(("name", "mutate"), [
    ("baseline-manifest-root-hash", lambda m: m.update(root_hash=DIGEST_B)),
    ("baseline-manifest-entry-hash", lambda m: m["entries"][0].update(h=DIGEST_B)),
    ("baseline-manifest-entry-unknown-field", lambda m: m["entries"][0].update(extra=True)),
    ("baseline-manifest-scope-change", lambda m: m["scope"].update(root_id="other")),
    ("baseline-manifest-extra-field", lambda m: m.update(extra_field=True)),
])
def test_tampered_embedded_baseline_manifest_is_rejected(
    name: str, mutate: Callable[[dict[str, Any]], None],
) -> None:
    report = _base_report()
    mutate(report["evidence"]["baseline"]["manifest"])
    errors = report_errors(report)
    assert any(error.startswith("/evidence/baseline/manifest:") for error in errors)


@pytest.mark.parametrize(("name", "mutate"), [
    ("observed-manifest-root-hash", lambda m: m.update(root_hash=DIGEST_B)),
    ("observed-manifest-entry-hash", lambda m: m["entries"][0].update(h=DIGEST_B)),
    ("observed-manifest-entry-unknown-field", lambda m: m["entries"][0].update(extra=True)),
    ("observed-manifest-extra-field", lambda m: m.update(extra_field=True)),
])
def test_tampered_embedded_observed_manifest_is_rejected(
    name: str, mutate: Callable[[dict[str, Any]], None],
) -> None:
    report = _base_report()
    mutate(report["evidence"]["observed"]["manifest"])
    errors = report_errors(report)
    assert any(error.startswith("/evidence/observed/manifest:") for error in errors)


@pytest.mark.parametrize(("name", "mutate"), [
    ("record-trust-status", lambda r: r.update(trust_status="trusted")),
    ("record-extra-field", lambda r: r.update(extra_field=True)),
    ("record-missing-field", lambda r: r.pop("ignored_path_count")),
    ("record-manifest-path", lambda r: r.update(manifest_path="../manifest.json")),
    ("record-root-hash", lambda r: r.update(root_hash=DIGEST_B)),
    ("record-ignore-digest", lambda r: r.update(ignore_digest=DIGEST_B)),
])
def test_tampered_embedded_baseline_record_is_rejected(
    name: str, mutate: Callable[[dict[str, Any]], None],
) -> None:
    report = _base_report()
    mutate(report["evidence"]["baseline"]["record"])
    with pytest.raises(ReportSchemaError):
        validate_report(report)


@pytest.mark.parametrize("validated", [True, False])
@pytest.mark.parametrize("held_at", ["report", "external_reference"])
def test_embedded_baseline_record_digest_tamper_is_rejected(
    validated: bool, held_at: str,
) -> None:
    report = _base_report()
    report["baseline"]["record_digest"]["held_at"] = held_at
    validate_report(report)
    report["baseline"]["validated"] = validated
    report["baseline"]["record_digest"]["value"] = DIGEST_A
    errors = report_errors(report)
    assert any(error.startswith("/baseline/record_digest/value:") for error in errors)


def test_embedded_baseline_coverage_gap_cross_check_is_reused() -> None:
    report = _base_report()
    manifest = report["evidence"]["baseline"]["manifest"]
    manifest["entries"][0].update(s=1, obs="io_error")
    manifest["entries"][0].pop("h")
    rebuilt = build_manifest(
        manifest["scope"], manifest["capture"], manifest["entries"], manifest["provenance"],
    )
    report["evidence"]["baseline"]["manifest"] = rebuilt
    report["evidence"]["observed"]["manifest"] = rebuilt
    digest = manifest_digest(rebuilt)
    for side in ("baseline", "observed"):
        report[side].update(
            manifest_id=digest,
            manifest_digest=digest,
            root_hash=rebuilt["root_hash"],
            scope_hash=scope_hash(rebuilt["scope"]),
        )
    record = report["evidence"]["baseline"]["record"]
    record.update(root_hash=rebuilt["root_hash"], manifest_digest=digest)
    record["coverage_gaps"] = [{"path": "payload/state.bin", "kind": "io_error", "detail": "x"}]
    report["baseline"]["record_digest"]["value"] = sha256_prefixed(canonical_bytes(record))
    validate_report(report)

    record["coverage_gaps"] = []
    report["baseline"]["record_digest"]["value"] = sha256_prefixed(canonical_bytes(record))
    with pytest.raises(ReportSchemaError, match="coverage_gaps"):
        validate_report(report)


@pytest.mark.parametrize(("name", "path", "value"), [
    ("baseline-id", ("baseline", "baseline_id"), "bl-other"),
    ("baseline-task-id", ("baseline", "task_id"), "task-other"),
    ("baseline-manifest-id", ("baseline", "manifest_id"), DIGEST_A),
    ("baseline-manifest-digest", ("baseline", "manifest_digest"), DIGEST_A),
    ("baseline-root-hash", ("baseline", "root_hash"), DIGEST_A),
    ("baseline-scope-hash", ("baseline", "scope_hash"), DIGEST_A),
    ("observed-manifest-id", ("observed", "manifest_id"), DIGEST_A),
    ("observed-manifest-digest", ("observed", "manifest_digest"), DIGEST_A),
    ("observed-root-hash", ("observed", "root_hash"), DIGEST_A),
    ("observed-scope-hash", ("observed", "scope_hash"), DIGEST_A),
])
def test_top_level_references_must_match_embedded_objects(
    name: str, path: tuple[str, str], value: str,
) -> None:
    report = _base_report()
    report[path[0]][path[1]] = value
    errors = report_errors(report)
    pointer = f"/{path[0]}/{path[1]}:"
    assert any(error.startswith(pointer) for error in errors)


def test_validated_true_requires_valid_embedded_record_and_manifest() -> None:
    report = _base_report()
    report["evidence"]["baseline"]["record"] = {}
    with pytest.raises(ReportSchemaError, match="/evidence/baseline/record"):
        validate_report(report)
    report = _base_report()
    report["evidence"]["baseline"]["manifest"] = None
    with pytest.raises(ReportSchemaError, match="/evidence/baseline/manifest"):
        validate_report(report)


def test_validated_true_requires_record_digest() -> None:
    report = _base_report()
    report["baseline"]["record_digest"] = None
    errors = report_errors(report)
    assert any(
        error.startswith("/baseline/record_digest:")
        for error in errors
    )
    with pytest.raises(ReportSchemaError, match="/baseline/record_digest:"):
        validate_report(report)


def test_validated_false_accepts_existing_invalid_v_gate_evidence() -> None:
    report = _base_report()
    report["baseline"].update(
        validated=False,
        manifest_id=None,
        manifest_digest=None,
        root_hash=None,
        scope_hash=None,
        integrity_arrangement=None,
        integrity_arrangement_status="not_established",
        record_digest=None,
    )
    report["evidence"]["baseline"]["record"] = {"arbitrary": "invalid record body"}
    report["evidence"]["baseline"]["manifest"] = {"invalid": True}
    report["evidence"]["observed"] = None
    report["observed"] = {
        "manifest_id": None,
        "root_hash": None,
        "manifest_digest": None,
        "scope_hash": None,
    }
    report["comparison"] = {"performed": False, "outcome": "NOT_PERFORMED"}
    report["diagnostic_only"] = False
    report["discrepancies"] = []
    report["coverage_gaps"] = []
    report["result"] = "UNKNOWN"
    report["result_reason"] = "invalid_manifest"
    report["result_reasons"] = ["invalid_manifest"]
    validate_report(report)


@pytest.mark.parametrize("field", ["manifest_digest", "manifest_id"])
def test_validated_false_with_manifest_claim_rejects_forged_embedded_manifest(
    field: str,
) -> None:
    report = _base_report()
    report["baseline"].update(
        validated=False,
        manifest_digest=DIGEST_B if field == "manifest_digest" else None,
        manifest_id=DIGEST_B if field == "manifest_id" else None,
        record_digest=None,
    )
    report["evidence"]["baseline"]["manifest"] = {"forged": True}
    errors = report_errors(report)
    assert any(error.startswith("/evidence/baseline/manifest:") for error in errors)


def test_validated_false_with_record_digest_claim_rejects_forged_embedded_record() -> None:
    report = _base_report()
    report["baseline"]["validated"] = False
    report["evidence"]["baseline"]["record"] = {"forged": "record body"}
    errors = report_errors(report)
    assert any(error.startswith("/evidence/baseline/record:") for error in errors)


@pytest.mark.parametrize(("field", "value"), [
    ("baseline_id", "bl-other"),
    ("task_id", "task-other"),
])
def test_validated_false_record_claim_still_checks_record_identity_fields(
    field: str, value: str,
) -> None:
    report = _base_report()
    report["baseline"]["validated"] = False
    report["baseline"][field] = value
    errors = report_errors(report)
    assert any(error.startswith(f"/baseline/{field}:") for error in errors)


@pytest.mark.parametrize("status", ["declared", "substantiated"])
def test_performed_comparison_rejects_forged_observed_manifest_regardless_of_status(
    status: str,
) -> None:
    report = _base_report()
    report["evidence"]["observed"]["status"] = status
    report["evidence"]["observed"]["manifest"]["root_hash"] = DIGEST_B
    errors = report_errors(report)
    assert any(error.startswith("/evidence/observed/manifest:") for error in errors)


def test_performed_comparison_requires_embedded_observed_evidence() -> None:
    report = _base_report()
    report["evidence"]["observed"] = None
    report["observed"] = {
        "manifest_id": None,
        "manifest_digest": None,
        "root_hash": None,
        "scope_hash": None,
    }
    errors = report_errors(report)
    assert any(error.startswith("/evidence/observed:") for error in errors)


@pytest.mark.parametrize("field", ["manifest_id", "manifest_digest"])
def test_observed_reference_claim_rejects_forged_embedded_manifest(field: str) -> None:
    report = _base_report()
    report["comparison"] = {"performed": False, "outcome": "NOT_PERFORMED"}
    report["diagnostic_only"] = False
    report["result"] = "UNKNOWN"
    report["result_reason"] = "scope_mismatch"
    report["result_reasons"] = ["scope_mismatch"]
    report["observed"] = {
        "manifest_id": DIGEST_B if field == "manifest_id" else None,
        "manifest_digest": DIGEST_B if field == "manifest_digest" else None,
        "root_hash": None,
        "scope_hash": None,
    }
    report["evidence"]["observed"]["manifest"]["root_hash"] = DIGEST_B
    errors = report_errors(report)
    assert any(error.startswith("/evidence/observed/manifest:") for error in errors)


@pytest.mark.parametrize(("field", "value"), [
    ("manifest_id", DIGEST_A),
    ("manifest_digest", DIGEST_A),
    ("root_hash", DIGEST_A),
    ("scope_hash", DIGEST_A),
])
def test_observed_reference_without_embedded_evidence_is_rejected(
    field: str, value: str,
) -> None:
    report = _base_report()
    report["comparison"] = {"performed": False, "outcome": "NOT_PERFORMED"}
    report["diagnostic_only"] = False
    report["evidence"]["observed"] = None
    report["observed"] = {
        "manifest_id": None,
        "manifest_digest": None,
        "root_hash": None,
        "scope_hash": None,
    }
    report["observed"][field] = value
    report["result"] = "UNKNOWN"
    report["result_reason"] = "scope_mismatch"
    report["result_reasons"] = ["scope_mismatch"]
    errors = report_errors(report)
    assert any(error.startswith("/evidence/observed:") for error in errors)


def test_validate_report_cli_rejects_embedded_manifest_tamper(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    report = _base_report()
    report["evidence"]["baseline"]["manifest"]["root_hash"] = DIGEST_B
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    assert main(["validate-report", str(path)]) == 2
    captured = capsys.readouterr()
    assert captured.err == ""
    payload = json.loads(captured.out)
    assert payload["valid"] is False
    assert any(error.startswith("/evidence/baseline/manifest:") for error in payload["errors"])


def _set(path: tuple[str | int, ...], value: Any) -> Callable[[dict[str, Any]], None]:
    def mutate(report: dict[str, Any]) -> None:
        target: Any = report
        for part in path[:-1]:
            target = target[part]
        target[path[-1]] = value
    return mutate


def _delete(path: tuple[str | int, ...]) -> Callable[[dict[str, Any]], None]:
    def mutate(report: dict[str, Any]) -> None:
        target: Any = report
        for part in path[:-1]:
            target = target[part]
        del target[path[-1]]
    return mutate


def _assert_rejected(mutate: Callable[[dict[str, Any]], None]) -> None:
    report = _base_report()
    mutate(report)
    with pytest.raises(ReportSchemaError):
        validate_report(report)
    assert report_errors(report)


@pytest.mark.parametrize(("name", "mutate"), [
    ("performed-false-match", lambda r: r.update(comparison={"performed": False, "outcome": "MATCH"})),
    ("performed-false-differences", lambda r: r.update(comparison={"performed": False, "outcome": "DIFFERENCES"})),
    ("performed-true-not-performed", lambda r: r.update(comparison={"performed": True, "outcome": "NOT_PERFORMED"})),
    ("match-with-discrepancy", lambda r: r.update(discrepancies=[_difference_record(
        "CONTENT_CHANGED",
        baseline=_file_entry("payload/state.bin"),
        observed=_file_entry("payload/state.bin", content_digest=DIGEST_B),
    )])),
    ("differences-with-empty-discrepancies", lambda r: r.update(
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
    ("not-performed-with-coverage-gap", lambda r: r.update(
        comparison={"performed": False, "outcome": "NOT_PERFORMED"},
        coverage_gaps=[_difference_record(
            "COVERAGE_GAP",
            baseline=_file_entry("payload/state.bin"),
            observed=None,
        )],
    )),
])
def test_illegal_comparison_combinations_are_rejected(
    name: str, mutate: Callable[[dict[str, Any]], None],
) -> None:
    _assert_rejected(mutate)


@pytest.mark.parametrize("field", [
    "report_schema",
    "report_id",
    "adapter",
    "started_at",
    "time_source",
    "scope",
    "invariant_set",
    "independence",
    "policy",
    "baseline",
    "observed",
    "evidence",
    "comparison",
    "discrepancies",
    "coverage_gaps",
    "diagnostic_only",
    "metadata_shortcut",
    "limitations",
    "result",
    "result_reason",
    "result_reasons",
])
def test_missing_required_top_level_fields_are_rejected(field: str) -> None:
    _assert_rejected(_delete((field,)))


@pytest.mark.parametrize(("name", "mutate"), [
    ("report-schema-version", _set(("report_schema",), "apriv-report/0.2")),
    ("started-at-type", _set(("started_at",), 123)),
    ("discrepancies-type", _set(("discrepancies",), {})),
    ("result-enum", _set(("result",), "OK")),
    ("diagnostic-type", _set(("diagnostic_only",), "false")),
    ("baseline-validated-type", _set(("baseline", "validated"), "true")),
    ("baseline-selected-by-enum", _set(("baseline", "selected_by"), "agent")),
    ("baseline-dimension-enum", _set(("baseline", "dimensions", "integrity"), "unknown")),
    ("baseline-dimension-missing", _delete(("baseline", "dimensions", "freshness"))),
    ("baseline-digest-pattern", _set(("baseline", "root_hash"), "sha256:not-a-digest")),
    ("observed-missing-field", _delete(("observed", "scope_hash"))),
    ("adapter-missing-version", _delete(("adapter", "version"))),
    ("time-source-trust-boundary", _set(("time_source", "trust_boundary"), "nearby")),
    ("invariant-set-enum", _set(("invariant_set", "applied"), "custom")),
    ("independence-control-enum", _set(("independence", "control", "declared"), "C4")),
    ("independence-substantiated-enum", _set(("independence", "isolation", "substantiated"), "I9")),
    ("write-paths-type", _set(("independence", "evaluated_party_write_paths"), "unknown")),
    ("policy-author-kind", _set(("policy", "author", "kind"), "other")),
    ("policy-relation-enum", _set(("policy", "author_relation"), "inside")),
    ("policy-digest-pattern", _set(("policy", "policy_digest"), "sha256:short")),
    ("metadata-shortcut-type", _set(("metadata_shortcut", "used"), "false")),
    ("evidence-baseline-missing-record", _delete(("evidence", "baseline", "record"))),
    ("evidence-observed-missing-manifest", _delete(("evidence", "observed", "manifest"))),
])


def test_wrong_types_enums_and_missing_nested_fields_are_rejected(
    name: str, mutate: Callable[[dict[str, Any]], None],
) -> None:
    _assert_rejected(mutate)


@pytest.mark.parametrize(("name", "mutate"), [
    ("unknown-empty-reasons", lambda r: r.update(result_reasons=[], result_reason=None)),
    ("unknown-null-reason", lambda r: r.update(result_reason=None)),
    ("unknown-reason-not-first", lambda r: r.update(result_reason="quiescence")),
    ("unknown-reason-not-token", lambda r: r.update(
        result_reasons=["made_up_reason"],
        result_reason="made_up_reason",
    )),
    ("unknown-duplicate-reason", lambda r: r.update(
        result_reasons=[REASONS[0]] + REASONS,
    )),
    ("unknown-reasons-out-of-order", lambda r: r.update(
        result_reasons=["unsigned_baseline", "integrity_reference"] + REASONS[2:],
        result_reason="unsigned_baseline",
    )),
    ("baseline-dimension-order", lambda r: r.update(
        result_reasons=[
            "baseline_dimension:provenance",
            "baseline_dimension:completeness",
        ],
        result_reason="baseline_dimension:provenance",
    )),
    ("pass-with-reasons", lambda r: r.update(
        result="PASS",
        result_reason=REASONS[0],
        result_reasons=list(REASONS),
    )),
    ("coverage-gap-token-without-record", lambda r: r.update(
        result_reasons=[
            "integrity_reference",
            "unsigned_baseline",
            "baseline_dimension:capture_context",
            "baseline_dimension:completeness",
            "baseline_dimension:integrity",
            "baseline_dimension:provenance",
            "baseline_dimension:relevance",
            "coverage_gap",
            "control_level",
            "isolation_level",
            "quiescence",
        ],
        result_reason="integrity_reference",
    )),
    ("v-reason-with-performed-comparison", lambda r: r.update(
        result_reasons=["invalid_manifest"] + REASONS,
        result_reason="invalid_manifest",
    )),
    ("not-performed-without-v-reason", lambda r: r.update(
        comparison={"performed": False, "outcome": "NOT_PERFORMED"},
        diagnostic_only=False,
        discrepancies=[],
        coverage_gaps=[],
    )),
    ("diagnostic-only-inconsistent", lambda r: r.update(diagnostic_only=False)),
])


def test_wrong_reason_relationships_are_rejected(
    name: str, mutate: Callable[[dict[str, Any]], None],
) -> None:
    _assert_rejected(mutate)


def test_pass_and_drift_reason_rules_are_enforced() -> None:
    pass_with_reason = _valid_pass_report()
    pass_with_reason["result_reasons"] = ["control_level"]
    pass_with_reason["result_reason"] = "control_level"
    with pytest.raises(ReportSchemaError):
        validate_report(pass_with_reason)

    drift_bad_first = _valid_drift_report()
    drift_bad_first["result_reasons"] = ["control_level", "isolation_level"]
    drift_bad_first["result_reason"] = "isolation_level"
    with pytest.raises(ReportSchemaError):
        validate_report(drift_bad_first)

    drift_reason_without_reasons = _valid_drift_report()
    drift_reason_without_reasons["result_reason"] = "control_level"
    with pytest.raises(ReportSchemaError):
        validate_report(drift_reason_without_reasons)

    drift_with_t_reason = _valid_drift_report()
    drift_with_t_reason["result_reasons"] = ["integrity_reference"]
    drift_with_t_reason["result_reason"] = "integrity_reference"
    with pytest.raises(ReportSchemaError):
        validate_report(drift_with_t_reason)


@pytest.mark.parametrize(("name", "mutate"), [
    ("removed-with-observed-side", lambda r: r.update(
        discrepancies=[_difference_record(
            "REMOVED_SINCE_BASELINE",
            baseline=_file_entry("payload/state.bin"),
            observed=_file_entry("payload/state.bin"),
        )],
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
    ("residual-with-baseline-side", lambda r: r.update(
        discrepancies=[_difference_record(
            "RESIDUAL",
            baseline=_file_entry("payload/state.bin"),
            observed=_file_entry("payload/state.bin"),
        )],
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
    ("discrepancy-kind-coverage-gap", lambda r: r.update(
        discrepancies=[_difference_record(
            "COVERAGE_GAP",
            baseline=_file_entry("payload/state.bin"),
            observed=_file_entry("payload/state.bin"),
        )],
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
    ("coverage-kind-wrong", lambda r: r.update(
        coverage_gaps=[_difference_record(
            "CONTENT_CHANGED",
            baseline=_file_entry("payload/state.bin"),
            observed=_file_entry("payload/state.bin"),
        )],
    )),
    ("coverage-both-sides-null", lambda r: r.update(
        coverage_gaps=[_difference_record("COVERAGE_GAP", baseline=None, observed=None)],
    )),
    ("difference-side-fabricated-empty-object", lambda r: r.update(
        discrepancies=[_difference_record(
            "CONTENT_CHANGED",
            baseline={},
            observed=_file_entry("payload/state.bin"),
        )],
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
    ("difference-side-missing-key", lambda r: r.update(
        comparison={"performed": True, "outcome": "DIFFERENCES"},
        discrepancies=[{
            "p": "payload/state.bin",
            "kind": "CONTENT_CHANGED",
            "baseline": _file_entry("payload/state.bin"),
        }],
    )),
    ("difference-entry-path-mismatch", lambda r: r.update(
        discrepancies=[_difference_record(
            "CONTENT_CHANGED",
            baseline=_file_entry("other.bin"),
            observed=_file_entry("payload/state.bin"),
            path="payload/state.bin",
        )],
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
    ("file-entry-missing-hash-and-obs", lambda r: r.update(
        discrepancies=[_difference_record(
            "CONTENT_CHANGED",
            baseline={"p": "payload/state.bin", "t": "f", "s": 1},
            observed=_file_entry("payload/state.bin"),
        )],
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
    ("file-entry-invalid-obs", lambda r: r.update(
        discrepancies=[_difference_record(
            "CONTENT_CHANGED",
            baseline={"p": "payload/state.bin", "t": "f", "s": 1, "obs": "other"},
            observed=_file_entry("payload/state.bin"),
        )],
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
    ("file-entry-negative-size", lambda r: r.update(
        discrepancies=[_difference_record(
            "CONTENT_CHANGED",
            baseline={"p": "payload/state.bin", "t": "f", "s": -1, "obs": "io_error"},
            observed=_file_entry("payload/state.bin"),
        )],
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
    ("symlink-entry-missing-target", lambda r: r.update(
        discrepancies=[_difference_record(
            "TYPE_CHANGED",
            baseline={"p": "payload/state.bin", "t": "l"},
            observed=_file_entry("payload/state.bin"),
        )],
        comparison={"performed": True, "outcome": "DIFFERENCES"},
    )),
])


def test_invalid_discrepancy_and_coverage_records_are_rejected(
    name: str, mutate: Callable[[dict[str, Any]], None],
) -> None:
    _assert_rejected(mutate)


def _replace_baseline_workspace(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> tuple[Path, Path, Path]:
    root = tmp_path / "workspace"
    file = root / "payload" / "state.bin"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"alpha\n")
    assert main([
        "capture", "--root", str(root), "--store", str(tmp_path / "store"),
        "--root-id", "ws-schema", "--recovery-point-id", "rp-schema",
    ]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    return root, file, Path(json.loads(captured.out)["record_path"])


@requires_windows
def test_current_pipeline_diagnostic_match_report_validates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    root, _, record = _replace_baseline_workspace(tmp_path, capsys)
    assert main(["verify", "--root", str(root), "--baseline", str(record)]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["comparison"] == {"performed": True, "outcome": "MATCH"}
    validate_report(report)


@requires_windows
def test_current_pipeline_diagnostic_differences_report_validates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    root, file, record = _replace_baseline_workspace(tmp_path, capsys)
    file.write_bytes(b"omega\n")
    assert main(["verify", "--root", str(root), "--baseline", str(record)]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["comparison"] == {"performed": True, "outcome": "DIFFERENCES"}
    assert report["diagnostic_only"] is True
    validate_report(report)


@requires_windows
def test_current_pipeline_v_gate_report_validates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    root, _, record = _replace_baseline_workspace(tmp_path, capsys)
    manifest_path = record.with_name("manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["domain"] = "other-domain"
    manifest_path.write_bytes(canonical_bytes(manifest))

    assert main(["verify", "--root", str(root), "--baseline", str(record)]) == 2
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["comparison"] == {"performed": False, "outcome": "NOT_PERFORMED"}
    assert report["result"] == "UNKNOWN"
    assert report["diagnostic_only"] is False
    validate_report(report)
