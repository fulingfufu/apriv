"""Classify a completed join under the built-in default policy."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .compare import Comparison
from .models import AprivError


@dataclass(frozen=True)
class Classification:
    result: str
    diagnostic_only: bool
    reasons: list[str]
    dimensions: dict[str, str]


def classify_default(comparison: Comparison, policy: dict[str, Any]) -> Classification:
    """Evaluate the evidence available to this local, explicitly selected verification."""
    # The saved manifest declares provenance, capture context and a recovery
    # point. Verification has no independently accepted source or recovery
    # point, and no protected reference for the saved record or manifest.
    dimensions = {
        "provenance": "declared_only",
        "capture_context": "declared_only",
        "integrity": "not_established",
        "completeness": "not_established",
        "relevance": "declared_only",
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

    pass_reasons = []
    if comparison.coverage_gaps:
        pass_reasons.append("coverage_gap")
    # Neither independence axis is substantiated. UNKNOWN meets no minimum.
    pass_reasons.extend(("control_level", "isolation_level"))
    if policy["require_quiescent"]:
        pass_reasons.append("quiescence")

    if not trust_reasons:
        raise AprivError("a trusted verdict is outside the implemented verification path")
    return Classification("UNKNOWN", True, trust_reasons + pass_reasons, dimensions)
