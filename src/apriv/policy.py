"""Built-in verification policy from POLICY.md sections 1 and 4."""

from __future__ import annotations

from typing import Any


def default_policy() -> dict[str, Any]:
    """Return the complete, unmodified default policy for a verification."""
    return {
        "schema": "apriv-policy/0.1",
        "policy_id": "apriv-default",
        "version": "0.1.0",
        "author": {"identity": "APRIV project", "kind": "specification"},
        "author_relation": "outside_evaluated",
        "required_baseline_dimensions": [
            "provenance", "capture_context", "integrity", "completeness", "relevance",
        ],
        "min_control_level": "C2",
        "min_isolation_level": "I1",
        "max_coverage_gaps": 0,
        "allow_unsigned_baseline": False,
        "require_quiescent": True,
        "require_recovery_point": True,
        "require_protected_integrity_reference": True,
        "allow_self_authored_pass": False,
        "invariant_set": "domain_default",
        "freshness_window_seconds": None,
        "hash_algorithms": ["sha256"],
        "allow_metadata_shortcut": False,
        "time_source_outside_boundary_required": True,
    }
