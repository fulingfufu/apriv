"""Run a fresh observation against a selected baseline without writing to its store."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from . import __version__
from .baseline import read_baseline_candidate, validate_baseline_binding
from .classify import assess_policy, classify
from .compare import (
    baseline_precheck_blockers, comparison_blockers, inspect_manifest, join_manifests,
)
from .fs_adapter import capture_workspace, utc_timestamp
from .models import BaselineStoreError, ComparisonError
from .policy import PolicyValidationError, default_policy, load_policy, policy_report_fields
from .report import build_report
from .report_schema import validate_report


def verify_workspace(
    *,
    root: str | os.PathLike[str],
    record_path: str | os.PathLike[str],
    identity: str,
    invocation_component: str | None = None,
    policy_path: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    saved = read_baseline_candidate(record_path)
    baseline = inspect_manifest(saved.manifest, parse_error=saved.manifest_error)
    record_error = saved.record_error
    if record_error is None and baseline.digest is not None:
        try:
            validate_baseline_binding(saved.record, baseline.document, baseline.digest)
        except BaselineStoreError as exc:
            record_error = str(exc)

    if policy_path is None:
        policy = default_policy()
        policy_valid = True
        policy_source_path = None
    else:
        policy_source_path = str(Path(policy_path).resolve())
        try:
            policy = load_policy(policy_path)
            policy_valid = True
        except PolicyValidationError as exc:
            policy = exc.document
            policy_valid = False
    policy_metadata, _ = policy_report_fields(policy, valid=policy_valid)
    comparison_hashes = policy["hash_algorithms"] if policy_valid else ["sha256"]
    started_at = utc_timestamp()
    capture = {
        "started_at": started_at,
        "finished_at": started_at,
        "time_source": {
            "kind": "local", "identity": "Windows system clock",
            "resolution": "1us", "deviation": "not measured",
        },
        "quiescence": "UNKNOWN",
        "adapter": "apriv-fs-adapter",
        "adapter_version": __version__,
    }
    baseline_validated = baseline.digest is not None and record_error is None
    observation = None
    observed = None
    if baseline_validated:
        observation = capture_workspace(
            root, baseline.document["scope"], capture,
            {
                "provider": "apriv-cli", "identity": identity,
                "policy_id": policy_metadata["policy_id"],
            },
        )
        observed = inspect_manifest(observation.manifest)
        blockers = comparison_blockers(baseline, observed, comparison_hashes)
    else:
        blockers = baseline_precheck_blockers(baseline, comparison_hashes)
        if record_error is not None:
            blockers.add("invalid_manifest")
    assessment = assess_policy(
        policy, baseline_validated=baseline_validated, policy_valid=policy_valid,
    )
    comparison = None
    if not blockers:
        if not baseline_validated or observed is None or observed.digest is None:
            raise ComparisonError("comparison inputs did not complete validation")
        comparison = join_manifests(baseline.document, observed.document)
    classification = classify(comparison, assessment, v_reasons=blockers)
    report = build_report(
        capture=capture,
        saved=saved,
        baseline=baseline,
        baseline_validated=baseline_validated,
        record_error=record_error,
        observation=observation,
        observed=observed,
        comparison=comparison,
        classification=classification,
        policy=policy,
        policy_valid=policy_valid,
        policy_source_path=policy_source_path,
        invocation_component=invocation_component,
    )
    validate_report(report)
    return report
