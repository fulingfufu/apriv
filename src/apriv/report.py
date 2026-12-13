"""Structured evidence and verification report generation."""

from __future__ import annotations

import uuid
from typing import Any

from . import __version__
from .canonical import canonical_bytes, sha256_prefixed
from .classify import Classification
from .compare import Comparison
from .fs_adapter import utc_timestamp
from .manifest import manifest_digest, scope_hash
from .models import CaptureResult


def _manifest_reference(manifest: dict[str, Any]) -> dict[str, str]:
    digest = manifest_digest(manifest)
    return {
        "manifest_id": digest,
        "manifest_digest": digest,
        "root_hash": manifest["root_hash"],
        "scope_hash": scope_hash(manifest["scope"]),
    }


def build_report(
    *,
    started_at: str,
    record: dict[str, Any],
    baseline: dict[str, Any],
    observation: CaptureResult,
    comparison: Comparison,
    classification: Classification,
    policy: dict[str, Any],
) -> dict[str, Any]:
    observed = observation.manifest
    scope = observed["scope"]
    capture = observed["capture"]
    limitations = list(dict.fromkeys([
        *record["limitations"],
        *observation.limitations,
        "Alternate data streams and hard links are not probed per object.",
        "No protected expected digest was supplied for the saved baseline. "
        "Read-back validation checks the stored artifacts for internal consistency only.",
        "Selection identifies the reference for comparison. The declared provider and recovery point "
        "have not been independently accepted.",
        "Timestamps use the local clock. Timing and whole-workspace quiescence are unsubstantiated.",
        "Control and isolation are unsubstantiated. The baseline store's write boundary is unknown.",
        "The comparison records differences between captured entries. The baseline trust blockers "
        "in result_reasons prevent a trusted recovery verdict.",
        "This run does not substantiate the conformance scenarios for independent execution "
        "or baseline-store protection.",
    ]))

    return {
        "report_schema": "apriv-report/0.1",
        "report_id": "vr-" + uuid.uuid4().hex,
        "apriv_version": __version__,
        "adapter": {"name": capture["adapter"], "version": capture["adapter_version"]},
        "started_at": started_at,
        "finished_at": utc_timestamp(),
        "time_source": capture["time_source"],
        "scope": {
            "root_id": scope["root_id"],
            "recovery_point_id": scope["recovery_point_id"],
            "include": None,
            "exclude": scope["ignore"],
            "coverage_note": (
                f"Ignored paths excluded. The saved record lists {record['ignored_path_count']} paths. "
                f"The observation counted {observation.ignored_path_count} paths."
            ),
        },
        "invariant_set": {"applied": "domain_default", "explicit": False},
        "independence": {
            "control": {"declared": "UNKNOWN", "substantiated": "UNKNOWN"},
            "isolation": {"declared": "UNKNOWN", "substantiated": "UNKNOWN"},
            "evaluated_party_write_paths": ["baseline store unknown", "report destination unknown"],
        },
        "policy": {
            **{key: policy[key] for key in ("policy_id", "version", "author", "author_relation")},
            "policy_digest": sha256_prefixed(canonical_bytes(policy)),
            "fields_relied_on": [
                "allow_unsigned_baseline", "hash_algorithms", "min_control_level", "min_isolation_level",
                "require_protected_integrity_reference", "require_quiescent", "require_recovery_point",
                "required_baseline_dimensions",
            ],
            "limitations": ["Built-in default. The installation's write boundary is unknown."],
        },
        "baseline": {
            "baseline_id": record["baseline_id"],
            "task_id": record["task_id"],
            "selected_by": "user",
            **_manifest_reference(baseline),
            "validated": True,
            "record_digest": {"value": sha256_prefixed(canonical_bytes(record)), "held_at": "report"},
            "dimensions": classification.dimensions,
            "integrity_arrangement": "unprotected",
        },
        "observed": _manifest_reference(observed),
        "evidence": {
            "baseline": {"status": "observed", "record": record, "manifest": baseline},
            "observed": {
                "status": "observed",
                "manifest": observed,
                "collection_issues": [issue.as_dict() for issue in observation.issues],
            },
            "policy_instance": policy,
        },
        "comparison": {"performed": True, "outcome": comparison.outcome},
        "discrepancies": comparison.discrepancies,
        "coverage_gaps": comparison.coverage_gaps,
        "diagnostic_only": classification.diagnostic_only,
        "metadata_shortcut": {"used": False, "declared_assumption": None, "measured_false_negative": None},
        "limitations": limitations,
        "result": classification.result,
        "result_reason": classification.reasons[0],
        "result_reasons": classification.reasons,
    }
