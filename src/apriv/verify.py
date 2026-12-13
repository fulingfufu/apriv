"""Run a fresh observation against a selected baseline without writing to its store."""

from __future__ import annotations

import os
from typing import Any

from . import __version__
from .baseline import load_baseline
from .classify import classify_default
from .compare import compare_manifests
from .fs_adapter import capture_workspace, utc_timestamp
from .models import ComparisonError
from .policy import default_policy
from .report import build_report


def verify_workspace(
    *,
    root: str | os.PathLike[str],
    record_path: str | os.PathLike[str],
    identity: str,
) -> dict[str, Any]:
    record, baseline = load_baseline(record_path)
    policy = default_policy()
    started_at = utc_timestamp()
    observation = capture_workspace(
        root,
        baseline["scope"],
        {
            "started_at": started_at,
            "finished_at": started_at,
            "time_source": {
                "kind": "local", "identity": "Windows system clock",
                "resolution": "1us", "deviation": "not measured",
            },
            "quiescence": "UNKNOWN",
            "adapter": "apriv-fs-adapter",
            "adapter_version": __version__,
        },
        {"provider": "apriv-cli", "identity": identity, "policy_id": policy["policy_id"]},
    )
    if any(
        manifest["hash_alg"] not in policy["hash_algorithms"]
        for manifest in (baseline, observation.manifest)
    ):
        raise ComparisonError("manifest hash algorithm is not allowed by the default policy")
    comparison = compare_manifests(baseline, observation.manifest)
    classification = classify_default(comparison, policy)
    return build_report(
        started_at=started_at,
        record=record,
        baseline=baseline,
        observation=observation,
        comparison=comparison,
        classification=classification,
        policy=policy,
    )
