"""Collect policy reasons and classify verification reports."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from .compare import V_REASON_ORDER, Comparison
from .models import ComparisonError
from .policy import BASELINE_DIMENSIONS

T_FIXED_REASON_ORDER = (
    "invalid_policy",
    "integrity_reference",
    "unsigned_baseline",
    "invariant_set",
    "invariant_set_unsupported",
)
P_REASON_ORDER = (
    "policy_provenance",
    "coverage_gap",
    "control_level",
    "isolation_level",
    "quiescence",
    "metadata_shortcut",
)
_DECLARED_DIMENSIONS = ("provenance", "capture_context", "relevance")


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


def reason_key(token: str) -> tuple[int, int, bytes]:
    """Order one reason token exactly as MANIFEST.md section 11.2 requires."""
    if token in V_REASON_ORDER:
        return (0, V_REASON_ORDER.index(token), b"")
    if token in T_FIXED_REASON_ORDER:
        return (1, T_FIXED_REASON_ORDER.index(token), b"")
    if token.startswith("baseline_dimension:"):
        name = token.partition(":")[2]
        return (1, len(T_FIXED_REASON_ORDER), name.encode("utf-8"))
    if token in P_REASON_ORDER:
        return (2, P_REASON_ORDER.index(token), b"")
    return (3, 0, token.encode("utf-8"))


def order_reasons(reasons: Iterable[str]) -> list[str]:
    return sorted(set(reasons), key=reason_key)


def assess_policy(
    policy: dict[str, Any],
    *,
    baseline_validated: bool,
    policy_valid: bool = True,
    metadata_shortcut_used: bool = False,
    applied_invariant_set: str = "domain_default",
) -> PolicyAssessment:
    """Collect applicable T- and P-class reasons from a policy instance."""
    if not policy_valid:
        declaration = "declared_only" if baseline_validated else "not_established"
        dimensions = {
            name: (declaration if name in _DECLARED_DIMENSIONS else "not_established")
            for name in BASELINE_DIMENSIONS
        }
        # The unsubstantiated axes fail independently of any policy threshold.
        return PolicyAssessment(
            ["invalid_policy"],
            ["control_level", "isolation_level"],
            dimensions,
        )

    declaration = "declared_only" if baseline_validated else "not_established"
    required = set(policy["required_baseline_dimensions"])
    if policy["require_recovery_point"]:
        required.add("relevance")
    if policy["freshness_window_seconds"] is not None:
        required.add("freshness")

    dimensions: dict[str, str] = {}
    for name in BASELINE_DIMENSIONS:
        if name not in required:
            dimensions[name] = "not_required"
        elif name in _DECLARED_DIMENSIONS:
            dimensions[name] = declaration
        else:
            dimensions[name] = "not_established"

    trust_reasons: list[str] = []
    if policy["require_protected_integrity_reference"]:
        trust_reasons.append("integrity_reference")
    if not policy["allow_unsigned_baseline"]:
        trust_reasons.append("unsigned_baseline")
    if policy["invariant_set"] in ("explicit", "both"):
        trust_reasons.append("invariant_set_unsupported")
    elif policy["invariant_set"] == "domain_default" and applied_invariant_set != "domain_default":
        trust_reasons.append("invariant_set")
    for dimension in sorted(required, key=lambda name: name.encode("utf-8")):
        if dimensions[dimension] != "established":
            trust_reasons.append(f"baseline_dimension:{dimension}")
    trust_reasons = order_reasons(trust_reasons)

    pass_reasons: list[str] = []
    if policy["author_relation"] == "evaluated_party" and not policy["allow_self_authored_pass"]:
        pass_reasons.append("policy_provenance")
    # Neither independence axis is substantiated; UNKNOWN satisfies no minimum
    # unless the policy explicitly waives substantiation (apriv-policy/0.2).
    if policy.get("require_substantiated_independence") is not False:
        pass_reasons.extend(["control_level", "isolation_level"])
    if policy["require_quiescent"]:
        pass_reasons.append("quiescence")
    if not policy["allow_metadata_shortcut"] and metadata_shortcut_used:
        pass_reasons.append("metadata_shortcut")
    pass_reasons = order_reasons(pass_reasons)
    return PolicyAssessment(trust_reasons, pass_reasons, dimensions)


def assess_default_policy(
    policy: dict[str, Any],
    *,
    baseline_validated: bool,
    metadata_shortcut_used: bool = False,
) -> PolicyAssessment:
    """Backward-compatible entry point for the built-in policy."""
    return assess_policy(
        policy,
        baseline_validated=baseline_validated,
        policy_valid=True,
        metadata_shortcut_used=metadata_shortcut_used,
    )


def classify(
    comparison: Comparison | None,
    assessment: PolicyAssessment,
    *,
    v_reasons: set[str],
) -> Classification:
    if v_reasons:
        reasons = order_reasons([
            *v_reasons,
            *assessment.trust_reasons,
            *assessment.pass_reasons,
        ])
        return Classification("UNKNOWN", False, reasons, assessment.dimensions)

    if comparison is None:
        raise ComparisonError("comparison result is required after the V gate")

    gap_reasons = ["coverage_gap"] if comparison.coverage_gaps else []
    reasons = order_reasons([
        *assessment.trust_reasons,
        *gap_reasons,
        *assessment.pass_reasons,
    ])

    if assessment.trust_reasons:
        return Classification("UNKNOWN", True, reasons, assessment.dimensions)

    if comparison.discrepancies or comparison.coverage_gaps:
        result = "DRIFT" if comparison.discrepancies else "UNKNOWN"
        return Classification(result, False, reasons, assessment.dimensions)

    if assessment.pass_reasons:
        return Classification("UNKNOWN", False, reasons, assessment.dimensions)
    return Classification("PASS", False, [], assessment.dimensions)


def classify_default(
    comparison: Comparison | None,
    assessment: PolicyAssessment,
    *,
    v_reasons: set[str],
) -> Classification:
    """Backward-compatible entry point for classification."""
    return classify(comparison, assessment, v_reasons=v_reasons)
