"""Policy validation, loading, reason collection, and verdict branches."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any, Callable

import pytest

from apriv.canonical import sha256_prefixed
from apriv.classify import PolicyAssessment, assess_policy, classify, order_reasons
from apriv.compare import Comparison
from apriv.policy import (
    PolicyFileError,
    PolicyValidationError,
    default_policy,
    fields_relied_on,
    load_policy,
    policy_relaxations,
    validate_policy,
)
from apriv.report import _policy_digest, _policy_limitations

ROOT = Path(__file__).resolve().parents[1]
LOCAL_DRIFT = ROOT / "examples" / "policies" / "local-drift.json"
LOCAL_PASS = ROOT / "examples" / "policies" / "local-pass.json"
POLICY_DOC = ROOT / "docs" / "POLICY.md"


def _policy() -> dict[str, Any]:
    return copy.deepcopy(default_policy())


def _local_pass() -> dict[str, Any]:
    return json.loads(LOCAL_PASS.read_text(encoding="utf-8"))


def _policy_doc_examples() -> list[dict[str, Any]]:
    text = POLICY_DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```json\n(.*?)\n```", text, flags=re.DOTALL)
    return [json.loads(block) for block in blocks]


def _invalid(mutator: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    policy = _policy()
    mutator(policy)
    return policy


def test_default_policy_matches_policy_doc_and_examples_validate() -> None:
    examples = _policy_doc_examples()
    assert len(examples) == 4
    assert examples[0] == default_policy()
    for example in examples:
        assert validate_policy(example) == example
    assert examples[3] == _local_pass()

    local = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    assert validate_policy(local) == local
    expected = _policy()
    expected["policy_id"] = "local-drift"
    expected["required_baseline_dimensions"] = []
    expected["require_protected_integrity_reference"] = False
    expected["allow_unsigned_baseline"] = True
    expected["require_recovery_point"] = False
    expected["author"] = {**expected["author"], "kind": "user"}
    expected["author_relation"] = "host_of_evaluated"
    assert local == expected


@pytest.mark.parametrize("mutation", [
    pytest.param(lambda p: p.pop("required_baseline_dimensions"), id="missing-field"),
    pytest.param(lambda p: p.__setitem__("future_field", 1), id="extra-field"),
    pytest.param(lambda p: p.pop("schema"), id="missing-schema"),
    pytest.param(lambda p: p.__setitem__("schema", "apriv-policy/0.2"), id="wrong-schema"),
    pytest.param(lambda p: p.__setitem__("schema", "APRIV-POLICY/0.1"), id="case-sensitive-schema"),
    pytest.param(lambda p: p.__setitem__("policy_id", ""), id="empty-policy-id"),
    pytest.param(lambda p: p.__setitem__("version", 1), id="version-not-string"),
    pytest.param(lambda p: p.__setitem__("author", {"identity": "x"}), id="author-missing-kind"),
    pytest.param(lambda p: p["author"].__setitem__("extra", 1), id="author-extra-field"),
    pytest.param(lambda p: p["author"].__setitem__("kind", "User"), id="author-kind-case"),
    pytest.param(lambda p: p["author"].__setitem__("identity", ""), id="author-empty-identity"),
    pytest.param(lambda p: p.__setitem__("author", "not-an-object"), id="author-type"),
    pytest.param(lambda p: p.__setitem__("author_relation", "OUTSIDE_EVALUATED"), id="relation-case"),
    pytest.param(lambda p: p.__setitem__("author_relation", "inside"), id="relation-enum"),
    pytest.param(lambda p: p.__setitem__("required_baseline_dimensions", ["integrity", "integrity"]),
                 id="dimension-duplicate"),
    pytest.param(lambda p: p.__setitem__("required_baseline_dimensions", ["unknown"]),
                 id="dimension-enum"),
    pytest.param(lambda p: p.__setitem__("required_baseline_dimensions", "integrity"),
                 id="dimension-type"),
    pytest.param(lambda p: p.__setitem__("min_control_level", "c2"), id="control-case"),
    pytest.param(lambda p: p.__setitem__("min_control_level", "C4"), id="control-enum"),
    pytest.param(lambda p: p.__setitem__("min_isolation_level", "I3"), id="isolation-enum"),
    pytest.param(lambda p: p.__setitem__("max_coverage_gaps", 1), id="gaps-one"),
    pytest.param(lambda p: p.__setitem__("max_coverage_gaps", -1), id="gaps-negative"),
    pytest.param(lambda p: p.__setitem__("max_coverage_gaps", True), id="gaps-bool"),
    pytest.param(lambda p: p.__setitem__("max_coverage_gaps", None), id="gaps-null"),
    pytest.param(lambda p: p.__setitem__("max_coverage_gaps", 0.0), id="gaps-float"),
    pytest.param(lambda p: p.__setitem__("max_coverage_gaps", "0"), id="gaps-string"),
    pytest.param(lambda p: p.__setitem__("freshness_window_seconds", 0), id="freshness-zero"),
    pytest.param(lambda p: p.__setitem__("freshness_window_seconds", -1), id="freshness-negative"),
    pytest.param(lambda p: p.__setitem__("freshness_window_seconds", True), id="freshness-bool"),
    pytest.param(lambda p: p.__setitem__("freshness_window_seconds", 1.5), id="freshness-float"),
    pytest.param(lambda p: p.__setitem__("hash_algorithms", ["md5"]), id="hash-md5"),
    pytest.param(lambda p: p.__setitem__("hash_algorithms", []), id="hash-empty"),
    pytest.param(lambda p: p.__setitem__("hash_algorithms", ["sha256", "sha256"]), id="hash-duplicate"),
    pytest.param(lambda p: p.__setitem__("hash_algorithms", ["SHA256"]), id="hash-case"),
    pytest.param(lambda p: p.__setitem__("allow_unsigned_baseline", 1), id="bool-type"),
    pytest.param(lambda p: p.__setitem__("require_quiescent", "true"), id="bool-string"),
    pytest.param(lambda p: p.__setitem__("invariant_set", "DOMAIN_DEFAULT"), id="invariant-case"),
    pytest.param(lambda p: p.__setitem__("invariant_set", "explicit-list"), id="invariant-enum"),
    pytest.param(lambda p: p.clear(), id="empty-object"),
])
def test_validate_policy_rejects_section_3_violations(mutation: Callable[[dict[str, Any]], None]) -> None:
    with pytest.raises(PolicyValidationError):
        validate_policy(_invalid(mutation))


@pytest.mark.parametrize("value", [[], "policy", None, 1])
def test_validate_policy_requires_json_object(value: Any) -> None:
    with pytest.raises(PolicyValidationError):
        validate_policy(value)


def test_valid_policy_accepts_empty_and_subset_dimensions_and_positive_window() -> None:
    policy = _policy()
    policy["required_baseline_dimensions"] = []
    validate_policy(policy)
    policy["required_baseline_dimensions"] = ["integrity", "isolation", "freshness"]
    policy["freshness_window_seconds"] = 3600
    validate_policy(policy)


def test_valid_02_policy_and_local_pass_load() -> None:
    local_pass = _local_pass()
    assert local_pass["schema"] == "apriv-policy/0.2"
    assert local_pass["require_substantiated_independence"] is False
    assert validate_policy(local_pass) == local_pass
    assert load_policy(LOCAL_PASS) == local_pass

    policy = copy.deepcopy(local_pass)
    policy["require_substantiated_independence"] = True
    assert validate_policy(policy) == policy

    readme = POLICY_DOC.read_text(encoding="utf-8")
    assert '"schema": "apriv-policy/0.2"' in readme
    assert "require_substantiated_independence" in readme


@pytest.mark.parametrize("mutator", [
    pytest.param(lambda p: p.pop("require_substantiated_independence"), id="missing"),
    pytest.param(lambda p: p.__setitem__("require_substantiated_independence", "false"), id="string"),
    pytest.param(lambda p: p.__setitem__("require_substantiated_independence", None), id="null"),
    pytest.param(lambda p: p.__setitem__("require_substantiated_independence", 0), id="int-zero"),
    pytest.param(lambda p: p.__setitem__("require_substantiated_independence", 1), id="int-one"),
])
def test_validate_02_requires_boolean_independence_field(
    mutator: Callable[[dict[str, Any]], None],
) -> None:
    policy = _local_pass()
    mutator(policy)
    with pytest.raises(PolicyValidationError):
        validate_policy(policy)


@pytest.mark.parametrize("value", [True, False])
def test_01_rejects_new_02_field_as_unknown(value: bool) -> None:
    policy = _policy()
    policy["require_substantiated_independence"] = value
    with pytest.raises(PolicyValidationError):
        validate_policy(policy)


def test_02_otherwise_uses_01_validation_rules() -> None:
    policy = _local_pass()
    policy["max_coverage_gaps"] = 1
    with pytest.raises(PolicyValidationError):
        validate_policy(policy)
    policy = _local_pass()
    policy["future_field"] = 1
    with pytest.raises(PolicyValidationError):
        validate_policy(policy)
    policy = _local_pass()
    del policy["required_baseline_dimensions"]
    with pytest.raises(PolicyValidationError):
        validate_policy(policy)


def test_load_policy_valid_and_operational_errors(tmp_path: Path) -> None:
    local = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    assert load_policy(LOCAL_DRIFT) == local

    missing = tmp_path / "missing.json"
    with pytest.raises(PolicyFileError):
        load_policy(missing)

    bad_json = tmp_path / "bad.json"
    bad_json.write_bytes(b"{not json")
    with pytest.raises(PolicyFileError):
        load_policy(bad_json)

    bad_utf8 = tmp_path / "bad-utf8.json"
    bad_utf8.write_bytes(b"\xff")
    with pytest.raises(PolicyFileError):
        load_policy(bad_utf8)

    for constant in (b"NaN", b"Infinity", b"-Infinity"):
        nan_policy = tmp_path / f"{constant.decode()}.json"
        nan_policy.write_bytes(b'{"max_coverage_gaps": ' + constant + b"}")
        with pytest.raises(PolicyFileError):
            load_policy(nan_policy)

    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text('{"schema":"a","schema":"b"}', encoding="utf-8")
    with pytest.raises(PolicyFileError):
        load_policy(duplicate)


def test_load_policy_schema_invalid_preserves_document(tmp_path: Path) -> None:
    invalid = _policy()
    invalid["max_coverage_gaps"] = 1
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(invalid), encoding="utf-8")
    with pytest.raises(PolicyValidationError) as captured:
        load_policy(path)
    assert captured.value.document == invalid
    assert captured.value.errors


def test_float_policy_digest_fallback_is_flagged_in_limitations() -> None:
    raw = {"schema": "apriv-policy/0.1", "max_coverage_gaps": 1.5}
    digest, fallback = _policy_digest(raw)
    assert fallback is True
    assert digest == sha256_prefixed(json.dumps(
        raw, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8"))
    notes = _policy_limitations(
        raw, valid=False, source_path="float-policy.json", digest_fallback=fallback,
    )
    assert any(
        "policy_digest fallback" in note
        and "apriv-canon/0.1" in note
        and "non-canonical" in note
        and "not independently reproducible" in note
        for note in notes
    )


def test_invalid_policy_reasons_and_order_with_and_without_gap() -> None:
    assessment = assess_policy({}, baseline_validated=True, policy_valid=False)
    assert assessment.trust_reasons == ["invalid_policy"]
    assert assessment.pass_reasons == ["control_level", "isolation_level"]

    match = classify(Comparison([], []), assessment, v_reasons=set())
    assert (match.result, match.diagnostic_only, match.reasons) == (
        "UNKNOWN", True, ["invalid_policy", "control_level", "isolation_level"],
    )
    gap = classify(
        Comparison([], [{"kind": "COVERAGE_GAP"}]), assessment, v_reasons=set(),
    )
    assert gap.reasons == ["invalid_policy", "coverage_gap", "control_level", "isolation_level"]


def test_policy_provenance_and_independence_reasons() -> None:
    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    policy["author_relation"] = "evaluated_party"
    assessment = assess_policy(policy, baseline_validated=True)
    assert "policy_provenance" in assessment.pass_reasons
    policy["allow_self_authored_pass"] = True
    assessment = assess_policy(policy, baseline_validated=True)
    assert "policy_provenance" not in assessment.pass_reasons

    for control, isolation in (("C0", "I0"), ("C2", "I1"), ("C3", "I2")):
        policy["min_control_level"] = control
        policy["min_isolation_level"] = isolation
        assessment = assess_policy(policy, baseline_validated=True)
        assert "control_level" in assessment.pass_reasons
        assert "isolation_level" in assessment.pass_reasons


def test_dimensions_and_recovery_freshness_requirements() -> None:
    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    assessment = assess_policy(policy, baseline_validated=True)
    assert assessment.trust_reasons == []
    assert assessment.dimensions == {
        "provenance": "not_required",
        "capture_context": "not_required",
        "integrity": "not_required",
        "completeness": "not_required",
        "relevance": "not_required",
        "isolation": "not_required",
        "freshness": "not_required",
    }

    policy["required_baseline_dimensions"] = ["isolation", "freshness"]
    assessment = assess_policy(policy, baseline_validated=True)
    assert assessment.dimensions["isolation"] == "not_established"
    assert assessment.dimensions["freshness"] == "not_established"
    assert "baseline_dimension:freshness" in assessment.trust_reasons
    assert "baseline_dimension:isolation" in assessment.trust_reasons

    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    policy["require_recovery_point"] = True
    assessment = assess_policy(policy, baseline_validated=True)
    assert assessment.dimensions["relevance"] == "declared_only"
    assert "baseline_dimension:relevance" in assessment.trust_reasons

    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    policy["freshness_window_seconds"] = 60
    assessment = assess_policy(policy, baseline_validated=True)
    assert assessment.dimensions["freshness"] == "not_established"
    assert assessment.trust_reasons.count("baseline_dimension:freshness") == 1

    policy["required_baseline_dimensions"] = ["relevance"]
    assessment = assess_policy(policy, baseline_validated=True)
    assert assessment.dimensions["relevance"] == "declared_only"
    assert assessment.trust_reasons.count("baseline_dimension:relevance") == 1


def test_integrity_unsigned_and_invariant_reasons() -> None:
    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    policy["require_protected_integrity_reference"] = True
    assessment = assess_policy(policy, baseline_validated=True)
    assert "integrity_reference" in assessment.trust_reasons

    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    policy["allow_unsigned_baseline"] = False
    assessment = assess_policy(policy, baseline_validated=True)
    assert "unsigned_baseline" in assessment.trust_reasons

    for invariant_set in ("explicit", "both"):
        policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
        policy["invariant_set"] = invariant_set
        validate_policy(policy)
        assessment = assess_policy(policy, baseline_validated=True)
        assert assessment.trust_reasons == ["invariant_set_unsupported"]

    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    assessment = assess_policy(policy, baseline_validated=True, applied_invariant_set="explicit")
    assert assessment.trust_reasons == ["invariant_set"]


def test_quiescence_and_metadata_shortcut_reasons() -> None:
    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    policy["require_quiescent"] = True
    assessment = assess_policy(policy, baseline_validated=True)
    assert "quiescence" in assessment.pass_reasons
    policy["require_quiescent"] = False
    assessment = assess_policy(policy, baseline_validated=True)
    assert "quiescence" not in assessment.pass_reasons

    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    policy["allow_metadata_shortcut"] = False
    assessment = assess_policy(
        policy, baseline_validated=True, metadata_shortcut_used=True,
    )
    assert "metadata_shortcut" in assessment.pass_reasons
    assessment = assess_policy(
        policy, baseline_validated=True, metadata_shortcut_used=False,
    )
    assert "metadata_shortcut" not in assessment.pass_reasons
    policy["allow_metadata_shortcut"] = True
    assessment = assess_policy(
        policy, baseline_validated=True, metadata_shortcut_used=True,
    )
    assert "metadata_shortcut" not in assessment.pass_reasons


def test_reason_ordering_covers_all_t_and_p_tokens() -> None:
    policy = _policy()
    policy["required_baseline_dimensions"] = [
        "provenance", "capture_context", "integrity", "completeness",
        "relevance", "isolation", "freshness",
    ]
    policy["freshness_window_seconds"] = 60
    policy["invariant_set"] = "both"
    policy["author_relation"] = "evaluated_party"
    assessment = assess_policy(
        policy, baseline_validated=True, metadata_shortcut_used=True,
    )
    expected_trust = [
        "integrity_reference",
        "unsigned_baseline",
        "invariant_set_unsupported",
        "baseline_dimension:capture_context",
        "baseline_dimension:completeness",
        "baseline_dimension:freshness",
        "baseline_dimension:integrity",
        "baseline_dimension:isolation",
        "baseline_dimension:provenance",
        "baseline_dimension:relevance",
    ]
    assert assessment.trust_reasons == expected_trust
    assert assessment.pass_reasons == [
        "policy_provenance", "control_level", "isolation_level", "quiescence", "metadata_shortcut",
    ]

    comparison = Comparison(
        [{"kind": "CONTENT_CHANGED"}], [{"kind": "COVERAGE_GAP"}],
    )
    verdict = classify(comparison, assessment, v_reasons=set())
    assert verdict.result == "UNKNOWN"
    assert verdict.diagnostic_only is True
    assert verdict.reasons == expected_trust + [
        "policy_provenance", "coverage_gap", "control_level", "isolation_level",
        "quiescence", "metadata_shortcut",
    ]
    assert order_reasons(reversed(verdict.reasons)) == verdict.reasons


def test_local_pass_waives_only_independence_and_can_reach_pass() -> None:
    policy = _local_pass()
    assessment = assess_policy(policy, baseline_validated=True)
    assert assessment.trust_reasons == []
    assert assessment.pass_reasons == []

    match = classify(Comparison([], []), assessment, v_reasons=set())
    assert (match.result, match.diagnostic_only, match.reasons) == ("PASS", False, [])

    drift = classify(
        Comparison([{"kind": "CONTENT_CHANGED"}], []), assessment, v_reasons=set(),
    )
    assert (drift.result, drift.diagnostic_only, drift.reasons) == ("DRIFT", False, [])

    gap = classify(
        Comparison([], [{"kind": "COVERAGE_GAP"}]), assessment, v_reasons=set(),
    )
    assert (gap.result, gap.diagnostic_only, gap.reasons) == (
        "UNKNOWN", False, ["coverage_gap"],
    )


def test_02_true_and_01_keep_control_and_isolation_reasons() -> None:
    policy = _local_pass()
    policy["require_substantiated_independence"] = True
    assessment = assess_policy(policy, baseline_validated=True)
    assert assessment.pass_reasons == ["control_level", "isolation_level"]
    match = classify(Comparison([], []), assessment, v_reasons=set())
    assert (match.result, match.diagnostic_only, match.reasons) == (
        "UNKNOWN", False, ["control_level", "isolation_level"],
    )

    policy_01 = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    assessment_01 = assess_policy(policy_01, baseline_validated=True)
    assert "control_level" in assessment_01.pass_reasons
    assert "isolation_level" in assessment_01.pass_reasons


def test_waived_independence_keeps_other_p_and_t_reasons() -> None:
    policy = _local_pass()
    policy["require_quiescent"] = True
    policy["author_relation"] = "evaluated_party"
    policy["allow_self_authored_pass"] = False
    assessment = assess_policy(
        policy, baseline_validated=True, metadata_shortcut_used=True,
    )
    assert assessment.pass_reasons == ["policy_provenance", "quiescence", "metadata_shortcut"]
    assert "control_level" not in assessment.pass_reasons
    assert "isolation_level" not in assessment.pass_reasons

    policy = _local_pass()
    policy["require_protected_integrity_reference"] = True
    assessment = assess_policy(policy, baseline_validated=True)
    assert assessment.trust_reasons == ["integrity_reference"]
    verdict = classify(Comparison([], []), assessment, v_reasons=set())
    assert (verdict.result, verdict.diagnostic_only, verdict.reasons) == (
        "UNKNOWN", True, ["integrity_reference"],
    )


def test_local_pass_relaxations_and_fields_relied_on() -> None:
    policy = _local_pass()
    relaxations = policy_relaxations(policy)
    fields = [line.split()[1] for line in relaxations]
    assert fields == sorted(fields, key=str.encode)
    assert "relaxed: require_substantiated_independence true→false" in relaxations

    fields_01 = fields_relied_on(custom=True, valid=True, schema="apriv-policy/0.1")
    fields_02 = fields_relied_on(custom=True, valid=True, schema="apriv-policy/0.2")
    assert fields_01 == fields_relied_on(custom=True, valid=True)
    assert "require_substantiated_independence" not in fields_01
    assert fields_02[-1] == "require_substantiated_independence"
    assert fields_02[:-1] == fields_01
    assert fields_relied_on(custom=True, valid=False, schema="apriv-policy/0.2") == []


def test_table_and_pass_branches_without_t_reasons() -> None:
    policy = json.loads(LOCAL_DRIFT.read_text(encoding="utf-8"))
    assessment = assess_policy(policy, baseline_validated=True)
    p_reasons = ["control_level", "isolation_level", "quiescence"]

    drift = classify(
        Comparison([{"kind": "CONTENT_CHANGED"}], []), assessment, v_reasons=set(),
    )
    assert (drift.result, drift.diagnostic_only, drift.reasons) == ("DRIFT", False, p_reasons)

    drift_gap = classify(
        Comparison([{"kind": "CONTENT_CHANGED"}], [{"kind": "COVERAGE_GAP"}]),
        assessment, v_reasons=set(),
    )
    assert (drift_gap.result, drift_gap.diagnostic_only, drift_gap.reasons) == (
        "DRIFT", False, ["coverage_gap", *p_reasons],
    )

    gap = classify(
        Comparison([], [{"kind": "COVERAGE_GAP"}]), assessment, v_reasons=set(),
    )
    assert (gap.result, gap.diagnostic_only, gap.reasons) == (
        "UNKNOWN", False, ["coverage_gap", *p_reasons],
    )

    match = classify(Comparison([], []), assessment, v_reasons=set())
    assert (match.result, match.diagnostic_only, match.reasons) == ("UNKNOWN", False, p_reasons)

    v_gate = classify(None, assessment, v_reasons={"ambiguous"})
    assert (v_gate.result, v_gate.diagnostic_only, v_gate.reasons) == (
        "UNKNOWN", False, ["ambiguous", *p_reasons],
    )

    pass_verdict = classify(
        Comparison([], []), PolicyAssessment([], [], {}), v_reasons=set(),
    )
    assert (pass_verdict.result, pass_verdict.diagnostic_only, pass_verdict.reasons) == (
        "PASS", False, [],
    )
