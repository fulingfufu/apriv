"""Deterministic comparison of baseline and observed workspace state."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Any

from .manifest import (
    MANIFEST_DOMAIN,
    MANIFEST_HASH_ALGORITHM,
    MANIFEST_SCHEMA,
    is_manifest_path,
    is_sha256_digest,
    manifest_digest,
    scope_hash,
)
from .models import ComparisonError, ManifestValidationError


V_REASON_ORDER = (
    "invalid_manifest", "schema_mismatch", "root_mismatch",
    "hash_algorithm", "scope_mismatch", "ambiguous",
)


@dataclass(frozen=True)
class ManifestCheck:
    document: Any
    digest: str | None = None
    scope_digest: str | None = None
    error: str | None = None
    ambiguous: bool = False
    root_id: str | None = None
    declared_root_hash: str | None = None

    def declaration(self, name: str) -> str | None:
        value = self.document.get(name) if isinstance(self.document, dict) else None
        return value if isinstance(value, str) and value else None


@dataclass(frozen=True)
class Comparison:
    discrepancies: list[dict[str, Any]]
    coverage_gaps: list[dict[str, Any]]

    @property
    def outcome(self) -> str:
        return "DIFFERENCES" if self.discrepancies else "MATCH"


def _has_fold_collision(entries: Any, scope: dict[str, Any]) -> bool:
    normalize = scope.get("normalize") == "nfc"
    fold_case = scope.get("case") == "insensitive-preserving"
    if not isinstance(entries, list) or not (normalize or fold_case):
        return False
    seen: dict[str, str] = {}
    for entry in entries:
        path = entry.get("p") if isinstance(entry, dict) else None
        if not is_manifest_path(path):
            continue
        key = unicodedata.normalize("NFC", path) if normalize else path
        if fold_case:
            key = key.casefold()
        if seen.setdefault(key, path) != path:
            return True
    return False


def inspect_manifest(value: Any, *, parse_error: str | None = None) -> ManifestCheck:
    if parse_error is not None:
        return ManifestCheck(value, error=parse_error)

    header = ManifestCheck(value)
    schema = header.declaration("schema")
    domain = header.declaration("domain")
    complete_profile = schema is not None and domain is not None
    error = None if complete_profile else "missing or invalid manifest schema or domain"
    if schema not in (None, MANIFEST_SCHEMA) or domain not in (None, MANIFEST_DOMAIN):
        # A different profile may define a different body and hash projection.
        return ManifestCheck(value, error=error)
    if schema is None and domain is None:
        return ManifestCheck(value, error=error)

    scope = value.get("scope")
    digest = scope_digest = None
    declared_root_hash = None
    if complete_profile:
        try:
            digest = manifest_digest(value)
        except ManifestValidationError as exc:
            error = str(exc)
        try:
            scope_digest = scope_hash(scope)
        except ManifestValidationError as exc:
            error = error or str(exc)
        root_hash = header.declaration("root_hash")
        if is_sha256_digest(root_hash):
            declared_root_hash = root_hash

    root_id = None
    ambiguous = False
    if isinstance(scope, dict):
        declared_root_id = scope.get("root_id")
        if isinstance(declared_root_id, str) and declared_root_id:
            root_id = declared_root_id
        ambiguous = _has_fold_collision(value.get("entries"), scope)
    return ManifestCheck(
        value, digest=digest, scope_digest=scope_digest, error=error,
        ambiguous=ambiguous, root_id=root_id, declared_root_hash=declared_root_hash,
    )


def comparison_blockers(
    baseline: ManifestCheck, observed: ManifestCheck | None, policy_hashes: list[str],
) -> set[str]:
    """Collect preconditions from available candidates before joining entries."""
    available = (baseline,) if observed is None else (baseline, observed)
    reasons = set()
    if any(side.error is not None for side in available):
        reasons.add("invalid_manifest")

    for name, supported in (("schema", MANIFEST_SCHEMA), ("domain", MANIFEST_DOMAIN)):
        left = baseline.declaration(name)
        # The CLI knows the adapter profile even when the baseline fails before capture.
        right = supported if observed is None else observed.declaration(name)
        if left is not None and right is not None:
            if left != right:
                reasons.add("schema_mismatch")
            elif left != supported:
                reasons.add("invalid_manifest")

    if any(
        (algorithm := side.declaration("hash_alg")) is not None
        and (algorithm != MANIFEST_HASH_ALGORITHM or algorithm not in policy_hashes)
        for side in available
    ):
        reasons.add("hash_algorithm")

    if observed is not None:
        if (
            baseline.root_id is not None
            and observed.root_id is not None
            and baseline.root_id != observed.root_id
        ):
            reasons.add("root_mismatch")
        if (
            baseline.scope_digest is not None
            and observed.scope_digest is not None
            and baseline.scope_digest != observed.scope_digest
        ):
            reasons.add("scope_mismatch")
    if any(side.ambiguous for side in available):
        reasons.add("ambiguous")
    return reasons


def _difference(baseline: dict[str, Any] | None, observed: dict[str, Any] | None) -> str | None:
    if baseline is None:
        return "RESIDUAL"
    if observed is None:
        return "REMOVED_SINCE_BASELINE"
    kind = baseline["t"]
    if kind != observed["t"]:
        # The adapter represents a reparse point it cannot open as other with
        # obs. This observation cannot distinguish it from a symbolic link.
        if {kind, observed["t"]} == {"l", "o"}:
            other = baseline if kind == "o" else observed
            if "obs" in other:
                return None
        return "TYPE_CHANGED"
    if kind == "f":
        if baseline["s"] != observed["s"]:
            return "CONTENT_CHANGED"
        if "h" in baseline and "h" in observed and baseline["h"] != observed["h"]:
            return "CONTENT_CHANGED"
    if kind == "l" and "obs" not in baseline and "obs" not in observed:
        if baseline["lt"] != observed["lt"]:
            return "LINK_CHANGED"
    return None


def compare_manifests(baseline: dict[str, Any], observed: dict[str, Any]) -> Comparison:
    """Join two valid manifests from the same scope by their exact paths."""
    blockers = comparison_blockers(
        inspect_manifest(baseline), inspect_manifest(observed), [MANIFEST_HASH_ALGORITHM],
    )
    if blockers:
        raise ComparisonError(", ".join(reason for reason in V_REASON_ORDER if reason in blockers))
    return join_manifests(baseline, observed)


def join_manifests(baseline: dict[str, Any], observed: dict[str, Any]) -> Comparison:
    """Join entries after the caller has checked the comparison preconditions."""
    baseline_entries = {entry["p"]: entry for entry in baseline["entries"]}
    observed_entries = {entry["p"]: entry for entry in observed["entries"]}
    discrepancies = []
    coverage_gaps = []
    for path in sorted(baseline_entries.keys() | observed_entries.keys(), key=str.encode):
        left = baseline_entries.get(path)
        right = observed_entries.get(path)
        record = {"p": path, "baseline": left, "observed": right}
        difference = _difference(left, right)
        if difference is not None:
            discrepancies.append({**record, "kind": difference})
        if any(entry is not None and ("obs" in entry or entry["t"] == "o") for entry in (left, right)):
            coverage_gaps.append({**record, "kind": "COVERAGE_GAP"})
    return Comparison(discrepancies, coverage_gaps)
