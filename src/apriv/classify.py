"""Classify verification under the built-in default policy."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .compare import V_REASON_ORDER, Comparison
from .models import AprivError


@dataclass(frozen=True)
class Classification:
    result: str
    diagnostic_only: bool
    reasons: list[str]
    dimensions: dict[str, str]


@dataclass(frozen=True)
class PolicyAssessment:
    trust_reasons: list[str]
    pass_reasons: list[str]
    dimensions: dict[str, str]


def assess_default_policy(policy: dict[str, Any], *, baseline_validated: bool) -> PolicyAssessment:
    """Collect the applicable trust and PASS blockers before the join."""
    # A validated baseline supplies declarations without establishing trust.
    # This local path has no independent acceptance or protected reference.
    declaration = "declared_only" if baseline_validated else "not_established"
    dimensions = {
        "provenance": declaration,
        "capture_context": declaration,
        "integrity": "not_established",
        "completeness": "not_established",
        "relevance": declaration,
        "isolation": "not_required",
        "freshness": "not_required",
    }
    required = set(policy["required_baseline_dimensions"])
    if policy["require_recovery_point"]:
        required.add("relevance")

    # MANIFEST §11.2 puts T-class reasons before P-class reasons. The
    # recomputed digests are held in the report, so neither protected-reference
    # requirement is satisfied.
    trust_reasons = []
    if policy["require_protected_integrity_reference"]:
        trust_reasons.append("integrity_reference")
    if not policy["allow_unsigned_baseline"]:
        trust_reasons.append("unsigned_baseline")
    for dimension in sorted(required):
        if dimensions[dimension] != "established":
            trust_reasons.append(f"baseline_dimension:{dimension}")

    # Neither independence axis is substantiated. UNKNOWN meets no minimum.
    pass_reasons = ["control_level", "isolation_level"]
    if policy["require_quiescent"]:
        pass_reasons.append("quiescence")
    return PolicyAssessment(trust_reasons, pass_reasons, dimensions)


def classify_default(
    comparison: Comparison | None, assessment: PolicyAssessment, *, v_reasons: set[str],
) -> Classification:
    if v_reasons:
        ordered = [reason for reason in V_REASON_ORDER if reason in v_reasons]
        reasons = ordered + assessment.trust_reasons + assessment.pass_reasons
        return Classification("UNKNOWN", False, reasons, assessment.dimensions)
    if comparison is None or not assessment.trust_reasons:
        raise AprivError("a trusted verdict is outside the implemented verification path")
    gap_reasons = ["coverage_gap"] if comparison.coverage_gaps else []
    reasons = assessment.trust_reasons + gap_reasons + assessment.pass_reasons
    return Classification("UNKNOWN", True, reasons, assessment.dimensions)
