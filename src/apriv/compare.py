"""Deterministic comparison of baseline and observed workspace state."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Any

from .manifest import validate_manifest
from .models import ComparisonError


@dataclass(frozen=True)
class Comparison:
    discrepancies: list[dict[str, Any]]
    coverage_gaps: list[dict[str, Any]]

    @property
    def outcome(self) -> str:
        return "DIFFERENCES" if self.discrepancies else "MATCH"


def _index(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    entries = {}
    seen = set()
    scope = manifest["scope"]
    for entry in manifest["entries"]:
        path = entry["p"]
        key = unicodedata.normalize("NFC", path) if scope["normalize"] == "nfc" else path
        if scope["case"] == "insensitive-preserving":
            key = key.casefold()
        if key in seen:
            raise ComparisonError(f"ambiguous manifest path: {path!r}")
        seen.add(key)
        entries[path] = entry
    return entries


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
    validate_manifest(baseline)
    validate_manifest(observed)
    if baseline["scope"] != observed["scope"]:
        raise ComparisonError("baseline and observed scopes differ")

    baseline_entries = _index(baseline)
    observed_entries = _index(observed)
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
