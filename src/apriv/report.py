"""Structured evidence and verification report generation."""

from __future__ import annotations

import json
import uuid
from typing import Any

from . import __version__
from .baseline import BaselineCandidate
from .canonical import canonical_bytes, sha256_prefixed
from .classify import Classification, T_FIXED_REASON_ORDER
from .compare import V_REASON_ORDER, Comparison, ManifestCheck
from .fs_adapter import utc_timestamp
from .models import CaptureResult
from .policy import fields_relied_on, policy_relaxations, policy_report_fields


def _manifest_reference(manifest: ManifestCheck | None) -> dict[str, str | None]:
    digest = manifest.digest if manifest is not None else None
    return {
        "manifest_id": digest,
        "manifest_digest": digest,
        "root_hash": manifest.declared_root_hash if manifest is not None else None,
        "scope_hash": manifest.scope_digest if manifest is not None else None,
    }


_POLICY_DIGEST_FALLBACK_LIMITATION = (
    "policy_digest fallback: the policy contains a value that apriv-canon/0.1 cannot "
    "serialize (such as a JSON float); policy_digest uses non-canonical JSON serialization "
    "and is not independently reproducible under POLICY.md section 6."
)


def _policy_digest(policy: Any) -> tuple[str, bool]:
    try:
        return sha256_prefixed(canonical_bytes(policy)), False
    except ValueError:
        # Invalid policy documents can contain a JSON float, which
        # apriv-canon/0.1 does not encode. Preserve a deterministic real
        # digest of the submitted value and disclose the fallback.
        serialized = json.dumps(
            policy, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        )
        return sha256_prefixed(serialized.encode("utf-8")), True


def _policy_limitations(
    policy: Any,
    *,
    valid: bool,
    source_path: str | None,
    digest_fallback: bool = False,
) -> list[str]:
    if valid and source_path is None:
        return ["Built-in default. The installation's write boundary is unknown."]
    notes: list[str] = []
    if source_path is not None:
        notes.append(f"Policy instance loaded from {source_path}.")
        notes.append(
            "That path is writable by the evaluated party, so the instance could have "
            "been changed between definition and use."
        )
    if not valid:
        _, substituted = policy_report_fields(policy, valid=False)
        notes.extend(
            f"substituted: {field} (original value missing or invalid)"
            for field in substituted
        )
        if not substituted:
            notes.append("substituted: none (all policy metadata fields copied verbatim)")
    else:
        notes.extend(policy_relaxations(policy))
    if digest_fallback:
        notes.append(_POLICY_DIGEST_FALLBACK_LIMITATION)
    return notes


def build_report(
    *,
    capture: dict[str, Any],
    saved: BaselineCandidate,
    baseline: ManifestCheck,
    baseline_validated: bool,
    record_error: str | None,
    observation: CaptureResult | None,
    observed: ManifestCheck | None,
    comparison: Comparison | None,
    classification: Classification,
    policy: Any,
    policy_valid: bool = True,
    policy_source_path: str | None = None,
    invocation_component: str | None = None,
) -> dict[str, Any]:
    record = saved.record
    integrity_arrangement = record["integrity_arrangement"] if baseline_validated else None
    if observed is not None and observed.scope_digest is not None:
        scope = observed.document["scope"]
        scope_note = None
    elif baseline.scope_digest is not None:
        scope = baseline.document["scope"]
        scope_note = "The report uses the baseline scope because no valid observed scope is available."
    else:
        scope = {}
        scope_note = "No valid scope is available for this report."
    coverage_note = "No observed manifest was produced."
    observed_evidence = None
    if observation is not None:
        coverage_note = f"The observation counted {observation.ignored_path_count} ignored paths."
        observed_evidence = {
            "status": "observed",
            "manifest": observation.manifest,
            "collection_issues": [issue.as_dict() for issue in observation.issues],
        }
    if saved.record_error is None:
        coverage_note += f" The saved record lists {record['ignored_path_count']} ignored paths."
    if scope_note is not None:
        coverage_note += f" {scope_note}"

    if comparison is None:
        coverage_note += " Join coverage was not evaluated."
        v_reasons = [reason for reason in classification.reasons if reason in V_REASON_ORDER]
        comparison_note = (
            f"Comparison was blocked by V-class reasons ({', '.join(v_reasons)}). "
            "Differences and invariant satisfaction were not evaluated. "
            "T-class reasons describe unmet trust requirements. "
            "P-class reasons describe unmet requirements for PASS only."
        )
    else:
        has_t_reason = any(
            reason in T_FIXED_REASON_ORDER
            or reason.startswith("baseline_dimension:")
            for reason in classification.reasons
        )
        if has_t_reason:
            comparison_note = (
                "The join evaluated captured entries. T-class reasons in result_reasons prevent a trusted recovery verdict."
            )
        else:
            comparison_note = "The join evaluated captured entries."
    limitations = list(dict.fromkeys([
        *(record["limitations"] if saved.record_error is None else ()),
        *(observation.limitations if observation is not None else ()),
        "Alternate data streams and hard links are not probed per object.",
        "File modification times (mtime) are informational fields excluded from the state projection and comparison; changing only mtime does not produce a discrepancy.",
        "No protected expected digest was supplied for the saved baseline. "
        "Read-back validation checks the stored artifacts for internal consistency only.",
        "Selection identifies the reference for comparison. Baseline provenance and relevance "
        "are not independently established.",
        "Verification uses the local clock. Time-source boundaries, timing and whole-workspace "
        "quiescence are unsubstantiated.",
        "Control and isolation are unsubstantiated. Storage write paths and shared failure domains are unknown.",
        comparison_note,
        "This run does not substantiate the conformance scenarios for independent execution "
        "or baseline-store protection.",
    ]))
    if integrity_arrangement in ("protected_outside", "protected_inside_separated"):
        limitations.append(
            "The record's protection declaration lacks independently verified continuous protection."
        )
    for label, error in (
        ("Saved baseline record", record_error),
        ("Baseline manifest", baseline.error),
        ("Observed manifest", observed.error if observed is not None else None),
    ):
        if error is not None:
            limitations.append(f"{label} validation failed: {error}")
    if observation is None:
        limitations.append("The workspace was not captured because the saved baseline could not be validated.")
        if "schema_mismatch" in classification.reasons:
            limitations.append(
                "The saved baseline declares a schema or domain incompatible with the adapter's expected profile."
            )

    policy_digest, digest_fallback = _policy_digest(policy)
    return {
        "report_schema": "apriv-report/0.1",
        "report_id": "vr-" + uuid.uuid4().hex,
        "apriv_version": __version__,
        "adapter": {"name": capture["adapter"], "version": capture["adapter_version"]},
        "started_at": capture["started_at"],
        "finished_at": utc_timestamp(),
        "time_source": {**capture["time_source"], "trust_boundary": "unknown"},
        "scope": {
            "root_id": scope.get("root_id"),
            "recovery_point_id": scope.get("recovery_point_id"),
            "include": None,
            "exclude": scope.get("ignore"),
            "coverage_note": coverage_note,
        },
        "invariant_set": {"applied": "domain_default", "explicit": False},
        "independence": {
            "control": {
                "declared": "UNKNOWN", "substantiated": "UNKNOWN",
                "invocation_component": invocation_component,
                "trigger_component": None, "trigger_identity": None,
                "limitations": ["The triggering component and identity are unverified."],
            },
            "isolation": {
                "declared": "UNKNOWN", "substantiated": "UNKNOWN",
                "separate_process": None, "shared_failure_domains": None,
            },
            "evaluated_party_write_paths": [
                "baseline store unknown", "evidence store unknown", "report destination unknown",
            ],
        },
        "policy": {
            **policy_report_fields(policy, valid=policy_valid)[0],
            "policy_digest": policy_digest,
            "fields_relied_on": fields_relied_on(
                custom=policy_source_path is not None,
                valid=policy_valid,
                schema=policy.get("schema") if isinstance(policy, dict) else None,
            ),
            "limitations": _policy_limitations(
                policy, valid=policy_valid, source_path=policy_source_path,
                digest_fallback=digest_fallback,
            ),
        },
        "baseline": {
            "baseline_id": saved.selected_id,
            "task_id": saved.declared_task_id,
            "selected_by": "user",
            **_manifest_reference(baseline),
            "validated": baseline_validated,
            "record_digest": (
                {"value": saved.record_digest, "held_at": "report"}
                if saved.record_digest is not None else None
            ),
            "dimensions": classification.dimensions,
            "integrity_arrangement": integrity_arrangement,
            "integrity_arrangement_status": (
                "declared_only" if integrity_arrangement is not None else "not_established"
            ),
        },
        "observed": _manifest_reference(observed),
        "evidence": {
            "baseline": {"status": "observed", "record": record, "manifest": baseline.document},
            "observed": observed_evidence,
            "policy_instance": policy,
        },
        "comparison": {
            "performed": comparison is not None,
            "outcome": comparison.outcome if comparison is not None else "NOT_PERFORMED",
        },
        "discrepancies": comparison.discrepancies if comparison is not None else [],
        "coverage_gaps": comparison.coverage_gaps if comparison is not None else [],
        "diagnostic_only": classification.diagnostic_only,
        "metadata_shortcut": {"used": False, "declared_assumption": None, "measured_false_negative": None},
        "limitations": limitations,
        "result": classification.result,
        "result_reason": classification.reasons[0] if classification.reasons else None,
        "result_reasons": classification.reasons,
    }
