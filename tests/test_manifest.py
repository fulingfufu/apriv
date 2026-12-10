from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from apriv.manifest import (
    build_manifest,
    load_manifest,
    manifest_digest,
    root_hash,
    scope_hash,
    validate_manifest,
)
from apriv.models import ManifestValidationError

_VECTORS = json.loads((Path(__file__).parents[1] / "conformance" / "expected-hashes.json").read_text())


def _capture() -> dict:
    return {
        "started_at": "2026-01-01T00:00:00Z",
        "finished_at": "2026-01-01T00:00:01Z",
        "time_source": {"kind": "local", "identity": "test", "resolution": "1us", "deviation": "not measured"},
        "quiescence": "UNKNOWN",
        "adapter": "apriv-fs-adapter",
        "adapter_version": "0.1.0",
    }


def _provenance() -> dict[str, str]:
    return {"provider": "test", "identity": "tester", "policy_id": "apriv-default"}


@pytest.mark.parametrize("vector", _VECTORS["vectors"], ids=lambda value: value["id"])
def test_independently_reviewed_hash_vectors(vector: dict) -> None:
    assert scope_hash(vector["scope"]) == vector["scope_hash"]
    assert root_hash(vector["scope"], vector["entries"]) == vector["root_hash"]
    manifest = build_manifest(vector["scope"], _capture(), vector["entries"], _provenance())
    assert manifest["root_hash"] == vector["root_hash"]


def test_mtime_is_excluded_from_root_hash() -> None:
    vector = _VECTORS["vectors"][1]
    without_mtime = vector["entries"]
    with_mtime = [dict(without_mtime[0], m=123456789)]
    assert root_hash(vector["scope"], without_mtime) == root_hash(vector["scope"], with_mtime)


def test_manifest_digest_survives_layout_changes(tmp_path: Path) -> None:
    vector = _VECTORS["vectors"][1]
    manifest = build_manifest(vector["scope"], _capture(), vector["entries"], _provenance())
    path = tmp_path / "pretty.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert manifest_digest(load_manifest(path)) == manifest_digest(manifest)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda value: value.update(extra=True),
        lambda value: value["entries"][0].update(unknown="x"),
        lambda value: value.update(root_hash="sha256:" + "0" * 64),
    ],
)
def test_invalid_manifest_is_rejected(mutation) -> None:
    vector = _VECTORS["vectors"][1]
    manifest = build_manifest(vector["scope"], _capture(), copy.deepcopy(vector["entries"]), _provenance())
    mutation(manifest)
    with pytest.raises(ManifestValidationError):
        validate_manifest(manifest)


def test_unsorted_entries_are_rejected() -> None:
    entries = [
        {"p": "b.txt", "t": "d"},
        {"p": "a.txt", "t": "d"},
    ]
    with pytest.raises(ManifestValidationError, match="sorted"):
        root_hash(_VECTORS["vectors"][1]["scope"], entries)


def test_empty_entries_require_explicit_empty_scope() -> None:
    vector = _VECTORS["vectors"][0]
    scope = dict(vector["scope"], expect_empty_root=False)
    with pytest.raises(ManifestValidationError):
        root_hash(scope, [])
