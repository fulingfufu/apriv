"""Manifest preconditions and verdict boundaries without a Windows capture."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from apriv.classify import PolicyAssessment, assess_default_policy, classify_default
from apriv.compare import (
    Comparison, baseline_precheck_blockers, compare_manifests, comparison_blockers, inspect_manifest,
)
from apriv.manifest import build_manifest
from apriv.models import ComparisonError
from apriv.policy import default_policy


@pytest.fixture
def manifest() -> dict:
    vectors = Path(__file__).parents[1] / "conformance" / "expected-hashes.json"
    vector = json.loads(vectors.read_text(encoding="utf-8"))["vectors"][0]
    capture = {
        "started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:00:01Z",
        "time_source": {"kind": "local", "identity": "test", "resolution": "1us", "deviation": "unknown"},
        "quiescence": "UNKNOWN", "adapter": "apriv-fs-adapter", "adapter_version": "0.1.0",
    }
    provenance = {"provider": "test", "identity": "tester", "policy_id": "apriv-default"}
    return build_manifest(vector["scope"], capture, vector["entries"], provenance)


@pytest.mark.parametrize("unsupported", [False, True], ids=["supported", "foreign"])
@pytest.mark.parametrize("missing", ["observed", "baseline"])
def test_missing_comparison_input_is_an_operational_error(manifest: dict, missing: str, unsupported: bool) -> None:
    candidate = inspect_manifest(dict(manifest, domain="other-domain") if unsupported else manifest)
    baseline = None if missing == "baseline" else candidate
    observed = None if missing == "observed" else candidate
    with pytest.raises(ComparisonError, match=rf"requires (?:a|an) {missing} manifest"):
        comparison_blockers(baseline, observed, ["sha256"])


@pytest.mark.parametrize(("changes", "expected"), [
    pytest.param({"schema": "apriv-manifest/9.0"}, {"schema_mismatch"}, id="different-schema"),
    pytest.param({"domain": "other-domain"}, {"schema_mismatch"}, id="different-domain"),
    pytest.param({"schema": None}, {"invalid_manifest"}, id="invalid-declaration"),
    pytest.param({}, set(), id="matching"),
])
def test_two_candidate_headers(manifest: dict, changes: dict, expected: set[str]) -> None:
    observed = dict(manifest, **changes)
    assert comparison_blockers(inspect_manifest(manifest), inspect_manifest(observed), ["sha256"]) == expected
    if not expected:
        assert compare_manifests(manifest, observed) == Comparison([], [])


def test_rejected_baseline_uses_only_the_adapter_profile(manifest: dict) -> None:
    foreign = inspect_manifest(dict(manifest, domain="other-domain"))
    assert baseline_precheck_blockers(foreign, ["sha256"]) == {"schema_mismatch"}
    assert comparison_blockers(foreign, foreign, ["sha256"]) == {"invalid_manifest"}
    malformed_json = inspect_manifest(None, parse_error="invalid JSON")
    assert baseline_precheck_blockers(malformed_json, ["sha256"]) == {"invalid_manifest"}


@pytest.mark.parametrize("different", [False, True], ids=["match", "differences"])
@pytest.mark.parametrize("gap", [False, True], ids=["complete", "gap"])
def test_default_verdict_is_diagnostic_for_every_join_outcome(different: bool, gap: bool) -> None:
    comparison = Comparison(
        [{"kind": "CONTENT_CHANGED"}] if different else [],
        [{"kind": "COVERAGE_GAP"}] if gap else [],
    )
    assessment = assess_default_policy(default_policy(), baseline_validated=True)
    assert assessment.trust_reasons[:2] == ["integrity_reference", "unsigned_baseline"]
    assert assessment.pass_reasons == ["control_level", "isolation_level", "quiescence"]
    verdict = classify_default(comparison, assessment, v_reasons=set())
    assert (verdict.result, verdict.diagnostic_only) == ("UNKNOWN", True)
    gap_reasons = ["coverage_gap"] if gap else []
    assert verdict.reasons == assessment.trust_reasons + gap_reasons + assessment.pass_reasons

    # The T-free branches follow the MANIFEST section 10.3 table and PASS gate.
    empty = PolicyAssessment([], [], {})
    if different:
        verdict = classify_default(comparison, empty, v_reasons=set())
        assert (verdict.result, verdict.diagnostic_only) == ("DRIFT", False)
        assert verdict.reasons == gap_reasons
    elif gap:
        verdict = classify_default(comparison, empty, v_reasons=set())
        assert (verdict.result, verdict.diagnostic_only, verdict.reasons) == (
            "UNKNOWN", False, ["coverage_gap"],
        )
    else:
        verdict = classify_default(comparison, empty, v_reasons=set())
        assert (verdict.result, verdict.diagnostic_only, verdict.reasons) == ("PASS", False, [])
