"""Baseline creation, durable file storage, and read-back validation."""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import __version__
from .canonical import canonical_bytes, sha256_prefixed
from .fs_adapter import capture_workspace, open_root_context, utc_timestamp
from .manifest import load_json_document, load_manifest, manifest_digest
from .models import (
    AprivError,
    BaselineCreationResult,
    BaselineStoreError,
    ManifestValidationError,
)

_RECORD_SCHEMA = "apriv-baseline-record/0.1"
_RECORD_FIELDS = {
    "schema", "baseline_id", "task_id", "root_id", "manifest_path",
    "capture_completed_at", "recovery_point_id", "root_hash", "manifest_digest",
    "creation_status", "trust_status", "integrity_arrangement", "coverage_gaps",
    "ignored_path_count", "ignore_digest", "limitations",
}


@dataclass(frozen=True)
class BaselineCandidate:
    selected_id: str
    record: dict[str, Any]
    record_digest: str | None
    manifest: Any
    record_error: str | None
    manifest_error: str | None

    @property
    def declared_task_id(self) -> str | None:
        if self.record.get("schema") != _RECORD_SCHEMA or self.record.get("baseline_id") != self.selected_id:
            return None
        task_id = self.record.get("task_id")
        return task_id if isinstance(task_id, str) and task_id else None


def _outside_workspace(root: Path, store: Path) -> bool:
    return store != root and root not in store.parents


def _write_atomic(path: Path, data: bytes) -> None:
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _validate_record(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != _RECORD_FIELDS:
        raise BaselineStoreError("baseline record fields are invalid")
    if value["schema"] != _RECORD_SCHEMA:
        raise BaselineStoreError("unsupported baseline record schema")
    for name in (
        "baseline_id", "root_id", "manifest_path", "capture_completed_at",
        "recovery_point_id", "root_hash", "manifest_digest", "creation_status",
        "trust_status", "integrity_arrangement", "ignore_digest",
    ):
        if not isinstance(value[name], str) or not value[name]:
            raise BaselineStoreError(f"baseline record field is invalid: {name}")
    if value["task_id"] is not None and (not isinstance(value["task_id"], str) or not value["task_id"]):
        raise BaselineStoreError("task_id must be a non-empty string or null")
    if value["creation_status"] != "created" or value["trust_status"] != "not_evaluated":
        raise BaselineStoreError("baseline record contains an invalid creation or trust state")
    if value["integrity_arrangement"] not in {"unprotected", "protected_outside", "protected_inside_separated"}:
        raise BaselineStoreError("invalid integrity arrangement")
    if not isinstance(value["ignored_path_count"], int) or isinstance(value["ignored_path_count"], bool) or value["ignored_path_count"] < 0:
        raise BaselineStoreError("invalid ignored path count")
    if not isinstance(value["limitations"], list) or not all(isinstance(item, str) for item in value["limitations"]):
        raise BaselineStoreError("invalid baseline limitations")
    if not isinstance(value["coverage_gaps"], list):
        raise BaselineStoreError("invalid baseline coverage gaps")
    for issue in value["coverage_gaps"]:
        if not isinstance(issue, dict) or set(issue) != {"path", "kind", "detail"}:
            raise BaselineStoreError("invalid coverage gap record")
        if not all(isinstance(issue[name], str) and issue[name] for name in ("path", "kind", "detail")):
            raise BaselineStoreError("invalid coverage gap values")
    return value


def read_baseline_candidate(record_path: str | os.PathLike[str]) -> BaselineCandidate:
    """Load the selected artifacts before judging their validity."""
    path = Path(record_path)
    try:
        record = load_json_document(path)
    except (OSError, ManifestValidationError) as exc:
        raise BaselineStoreError(f"cannot resolve the selected record's manifest: {exc}") from exc
    if not isinstance(record, dict) or record.get("manifest_path") != "manifest.json":
        raise BaselineStoreError("unsupported manifest reference")

    manifest = None
    manifest_error = None
    try:
        manifest = load_json_document(path.parent / "manifest.json")
    except OSError as exc:
        raise BaselineStoreError(f"cannot read the selected manifest: {exc}") from exc
    except ManifestValidationError as exc:
        manifest_error = str(exc)

    selected_id = path.absolute().parent.name
    record_digest = None
    record_error = None
    try:
        _validate_record(record)
        if record["baseline_id"] != selected_id:
            raise BaselineStoreError("baseline_id does not match its storage directory")
        record_digest = sha256_prefixed(canonical_bytes(record))
    except (BaselineStoreError, ValueError) as exc:
        record_error = str(exc)
    return BaselineCandidate(selected_id, record, record_digest, manifest, record_error, manifest_error)


def validate_baseline_binding(record: dict[str, Any], manifest: dict[str, Any], digest: str) -> None:
    if record["root_hash"] != manifest["root_hash"]:
        raise BaselineStoreError("record root_hash does not match the manifest")
    if record["manifest_digest"] != digest:
        raise BaselineStoreError("record manifest_digest does not match the manifest")
    if record["recovery_point_id"] != manifest["scope"]["recovery_point_id"]:
        raise BaselineStoreError("record recovery point does not match the manifest")
    if record["root_id"] != manifest["scope"]["root_id"]:
        raise BaselineStoreError("record root_id does not match the manifest")
    if record["capture_completed_at"] != manifest["capture"]["finished_at"]:
        raise BaselineStoreError("record capture time does not match the manifest")


def load_baseline(record_path: str | os.PathLike[str]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Read a saved record and manifest and verify their cross-references."""
    candidate = read_baseline_candidate(record_path)
    error = candidate.record_error or candidate.manifest_error
    if error is not None:
        raise BaselineStoreError(f"saved baseline is invalid: {error}")
    try:
        digest = manifest_digest(candidate.manifest)
    except ManifestValidationError as exc:
        raise BaselineStoreError(f"saved baseline is invalid: {exc}") from exc
    validate_baseline_binding(candidate.record, candidate.manifest, digest)
    return candidate.record, candidate.manifest


def create_baseline(
    *,
    root: str | os.PathLike[str],
    store: str | os.PathLike[str],
    root_id: str,
    recovery_point_id: str,
    task_id: str | None,
    provider: str,
    identity: str,
    policy_id: str,
    quiescence: str,
    expect_empty_root: bool,
    case: str,
    normalize: str,
    ignore: list[str],
    time_source_identity: str,
) -> BaselineCreationResult:
    """Capture and save a baseline, returning success only after read-back."""
    store_path = Path(store).resolve(strict=False)

    scope = {
        "root_id": root_id,
        "recovery_point_id": recovery_point_id,
        "expect_empty_root": expect_empty_root,
        "follow_symlinks": False,
        "case": case,
        "normalize": normalize,
        "ignore": list(ignore),
        "ignore_mode": "glob-v1",
    }
    capture = {
        "started_at": utc_timestamp(),
        "finished_at": utc_timestamp(),
        "time_source": {
            "kind": "local",
            "identity": time_source_identity,
            "resolution": "1us",
            "deviation": "not measured",
        },
        "quiescence": quiescence,
        "adapter": "apriv-fs-adapter",
        "adapter_version": __version__,
    }
    provenance = {"provider": provider, "identity": identity, "policy_id": policy_id}
    with open_root_context(root) as context:
        if not _outside_workspace(Path(context.dos_path), store_path):
            raise BaselineStoreError("baseline store must be outside the scanned workspace")
        captured = capture_workspace(context, scope, capture, provenance)
    manifest = captured.manifest
    digest = manifest_digest(manifest)
    baseline_id = "bl-" + uuid.uuid4().hex

    try:
        store_path.mkdir(parents=True, exist_ok=True)
        baseline_dir = store_path / baseline_id
        baseline_dir.mkdir(exist_ok=False)
        manifest_path = baseline_dir / "manifest.json"
        record_path = baseline_dir / "record.json"
        _write_atomic(manifest_path, canonical_bytes(manifest))
        loaded_manifest = load_manifest(manifest_path)
        if manifest_digest(loaded_manifest) != digest:
            raise BaselineStoreError("manifest read-back digest mismatch")

        record = {
            "schema": _RECORD_SCHEMA,
            "baseline_id": baseline_id,
            "task_id": task_id,
            "root_id": root_id,
            "manifest_path": "manifest.json",
            "capture_completed_at": manifest["capture"]["finished_at"],
            "recovery_point_id": recovery_point_id,
            "root_hash": manifest["root_hash"],
            "manifest_digest": digest,
            "creation_status": "created",
            "trust_status": "not_evaluated",
            "integrity_arrangement": "unprotected",
            "coverage_gaps": sorted(
                (issue.as_dict() for issue in captured.issues),
                key=lambda issue: (issue["path"].encode("utf-8"), issue["kind"], issue["detail"]),
            ),
            "ignored_path_count": captured.ignored_path_count,
            "ignore_digest": sha256_prefixed(canonical_bytes(scope["ignore"])),
            "limitations": list(captured.limitations),
        }
        _write_atomic(record_path, canonical_bytes(record))
        try:
            loaded_record, loaded_manifest = load_baseline(record_path)
            if loaded_record != record or loaded_manifest != manifest:
                raise BaselineStoreError("baseline read-back value mismatch")
        except Exception:
            record_path.unlink(missing_ok=True)
            raise
        return BaselineCreationResult(record, record_path, manifest_path)
    except AprivError:
        raise
    except OSError as exc:
        raise BaselineStoreError(f"cannot save and read back baseline: {exc}") from exc
