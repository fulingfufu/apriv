"""Baseline creation, durable file storage, and read-back validation."""

from __future__ import annotations

import ctypes
import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import __version__
from . import fs_adapter as _fs
from .canonical import canonical_bytes, sha256_prefixed
from .fs_adapter import capture_workspace, open_root_context, utc_timestamp
from .manifest import (
    load_json_document,
    manifest_digest,
    parse_json_document,
    validate_manifest,
)
from .models import (
    AprivError,
    BaselineCreationResult,
    BaselineStoreError,
    CaptureError,
    ManifestValidationError,
)

_RECORD_SCHEMA = "apriv-baseline-record/0.1"
_RECORD_FIELDS = {
    "schema", "baseline_id", "task_id", "root_id", "manifest_path",
    "capture_completed_at", "recovery_point_id", "root_hash", "manifest_digest",
    "creation_status", "trust_status", "integrity_arrangement", "coverage_gaps",
    "ignored_path_count", "ignore_digest", "limitations",
}
_GENERIC_WRITE = 0x40000000
_CREATE_NEW = 1
_FILE_SHARE_READ = 0x00000001
_WRITE_CHUNK = 1024 * 1024
_READ_CHUNK = 1024 * 1024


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


def validate_baseline_record(value: Any) -> dict[str, Any]:
    """Validate a stored or embedded baseline record and its manifest reference."""
    record = _validate_record(value)
    if record["manifest_path"] != "manifest.json":
        raise BaselineStoreError("unsupported manifest reference")
    return record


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
        validate_baseline_record(record)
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
    expected_ignore_digest = sha256_prefixed(canonical_bytes(manifest["scope"]["ignore"]))
    if record["ignore_digest"] != expected_ignore_digest:
        raise BaselineStoreError("record ignore_digest does not match the manifest")
    recorded_gaps = {(issue["path"], issue["kind"]) for issue in record["coverage_gaps"]}
    for entry in manifest["entries"]:
        expected_kinds: set[str] = set()
        if "obs" in entry:
            expected_kinds.add(entry["obs"])
            if entry["obs"] == "io_error":
                # Unstable files and directories are recorded as obs=io_error
                # while their collection issue kind is "unstable".
                expected_kinds.add("unstable")
        elif entry["t"] == "o":
            expected_kinds.add("unsupported")
        if expected_kinds and not any(
            (entry["p"], kind) in recorded_gaps for kind in expected_kinds
        ):
            raise BaselineStoreError(
                f"record coverage_gaps is missing a manifest-derived gap for {entry['p']!r}"
            )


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


# --- P2-02: handle-bound baseline store namespace and publication -----------


def _store_component(parsed: Any, index: int) -> str:
    if index == 0:
        return parsed.drive + "\\"
    return parsed.drive + "\\" + "\\".join(parsed.parts[:index])


def _store_component_label(parsed: Any, index: int) -> str:
    return "baseline store" if index == len(parsed.parts) else "baseline store path component"


class _StoreNamespace:
    """Pin the store root and its ancestors and verify their object identities."""

    def __init__(
        self, store: str | os.PathLike[str], workspace_identity: tuple[int, bytes],
    ) -> None:
        try:
            parsed = _fs._normalize_root_input(store, label="baseline store")
        except CaptureError as exc:
            raise BaselineStoreError(
                "baseline store must be outside the scanned workspace and use a safe path: "
                f"{exc}"
            ) from exc
        if _fs._drive_type(parsed.drive) == _fs._DRIVE_REMOTE:
            raise BaselineStoreError(
                "baseline store must be on a local drive outside the scanned workspace"
            )
        self._parsed = parsed
        self._workspace_identity = workspace_identity
        self._handles: list[int] = []
        self._identities: list[tuple[int, bytes]] = []
        self._components: list[str] = []
        self._created_components: list[str] = []

    @property
    def workspace_identity(self) -> tuple[int, bytes]:
        return self._workspace_identity

    @property
    def store_identity(self) -> tuple[int, bytes]:
        if not self._identities:
            raise BaselineStoreError("baseline store namespace is not pinned")
        return self._identities[-1]

    def open_existing(self) -> None:
        """Open and pin every existing store path component from the drive down."""
        total = len(self._parsed.parts) + 1
        for index in range(total):
            component = _store_component(self._parsed, index)
            label = _store_component_label(self._parsed, index)
            try:
                opened = _fs._open_component(component, label, missing_ok=True)
            except CaptureError as exc:
                raise BaselineStoreError(
                    "baseline store must be outside the scanned workspace and free of "
                    f"reparse points: {exc}"
                ) from exc
            if opened is None:
                break
            handle, identity = opened
            try:
                if identity == self._workspace_identity:
                    raise BaselineStoreError("baseline store must be outside the scanned workspace")
            except BaseException:
                _fs._close_handle(handle)
                raise
            self._handles.append(handle)
            self._identities.append(identity)
            self._components.append(component)
        if not self._handles:
            raise BaselineStoreError("baseline store namespace is unavailable")
        try:
            _fs._require_ntfs(self._handles[0], "baseline store")
        except CaptureError as exc:
            raise BaselineStoreError(f"baseline store namespace is invalid: {exc}") from exc

    def ensure_complete(self) -> None:
        """Verify existing components, create missing ones, and pin them all."""
        self.verify()
        total = len(self._parsed.parts) + 1
        while len(self._handles) < total:
            index = len(self._handles)
            component = _store_component(self._parsed, index)
            label = _store_component_label(self._parsed, index)
            try:
                os.mkdir(component)
            except OSError as exc:
                raise BaselineStoreError(
                    f"cannot create baseline store path component {component}: {exc}"
                ) from exc
            self._created_components.append(component)
            try:
                opened = _fs._open_component(component, label)
            except CaptureError as exc:
                raise BaselineStoreError(
                    f"baseline store path component is unsafe after creation: {exc}"
                ) from exc
            assert opened is not None
            handle, identity = opened
            try:
                if identity == self._workspace_identity:
                    raise BaselineStoreError("baseline store must be outside the scanned workspace")
                if self._identities and identity[0] != self._identities[-1][0]:
                    raise BaselineStoreError(
                        "baseline store path component is on a different volume from its parent"
                    )
            except BaseException:
                _fs._close_handle(handle)
                raise
            self._handles.append(handle)
            self._identities.append(identity)
            self._components.append(component)
        self.verify()

    def verify(self) -> None:
        """Re-open every pinned component name and require the same object identity."""
        for index, (component, expected) in enumerate(
            zip(self._components, self._identities, strict=True)
        ):
            label = _store_component_label(self._parsed, index)
            try:
                opened = _fs._open_component(component, label)
            except CaptureError as exc:
                raise BaselineStoreError(
                    f"baseline store namespace cannot be verified: {exc}"
                ) from exc
            assert opened is not None
            handle, identity = opened
            _fs._close_handle(handle)
            if identity != expected:
                raise BaselineStoreError(
                    f"baseline store namespace identity changed for {component}"
                )

    def final_path(self) -> str:
        if not self._handles:
            raise BaselineStoreError("baseline store namespace is not pinned")
        try:
            path = _fs._final_path(self._handles[-1], "baseline store")
        except CaptureError as exc:
            raise BaselineStoreError(f"baseline store has no usable final path: {exc}") from exc
        if not path.startswith("\\\\?\\") or path.startswith("\\\\?\\UNC\\"):
            raise BaselineStoreError(f"baseline store has an unexpected final path form: {path}")
        return path

    def close(self) -> None:
        handles, self._handles = self._handles, []
        for handle in reversed(handles):
            try:
                _fs._close_handle(handle)
            except OSError:
                pass

    def remove_created_components(self) -> None:
        for component in reversed(self._created_components):
            try:
                os.rmdir(component)
            except OSError:
                pass


def _open_new_pinned_file(path: str, label: str) -> tuple[int, tuple[int, bytes]]:
    handle = _fs._kernel().CreateFileW(
        path,
        _GENERIC_WRITE,
        _FILE_SHARE_READ,
        None,
        _CREATE_NEW,
        _fs._FILE_FLAG_BACKUP_SEMANTICS | _fs._FILE_FLAG_OPEN_REPARSE_POINT,
        None,
    )
    if handle is None or handle == _fs._INVALID_HANDLE_VALUE:
        raise BaselineStoreError(
            f"cannot create {label}: winerror={ctypes.get_last_error()}"
        )
    try:
        attributes, _ = _fs._attribute_tag(handle, path)
        if attributes & _fs._REPARSE_POINT:
            raise BaselineStoreError(f"{label} became a reparse point while being created")
        if attributes & _fs._FILE_ATTRIBUTE_DIRECTORY:
            raise BaselineStoreError(f"{label} is not a regular file")
        identity = _fs._file_id(handle, path)
    except BaseException:
        _fs._close_handle(handle)
        raise
    return handle, identity


def _write_file_handle(handle: int, data: bytes, label: str) -> None:
    kernel = _fs._kernel()
    offset = 0
    while offset < len(data):
        chunk = data[offset:offset + _WRITE_CHUNK]
        buffer = ctypes.create_string_buffer(chunk, len(chunk))
        written = ctypes.c_uint32(0)
        if not kernel.WriteFile(
            ctypes.c_void_p(handle), buffer, len(chunk), ctypes.byref(written), None,
        ):
            raise BaselineStoreError(
                f"cannot write {label}: winerror={ctypes.get_last_error()}"
            )
        if written.value == 0:
            raise BaselineStoreError(f"write to {label} made no progress")
        offset += written.value
    if not kernel.FlushFileBuffers(ctypes.c_void_p(handle)):
        raise BaselineStoreError(
            f"cannot flush {label}: winerror={ctypes.get_last_error()}"
        )


def _write_pinned_file(path: str, data: bytes, label: str) -> tuple[int, bytes]:
    handle, identity = _open_new_pinned_file(path, label)
    try:
        _write_file_handle(handle, data, label)
    finally:
        _fs._close_handle(handle)
    return identity


def _open_verified_read_file(
    path: str, label: str, expected_identity: tuple[int, bytes],
) -> int:
    handle = _fs._kernel().CreateFileW(
        path,
        _fs._FILE_READ_ACCESS | _fs._ATTRIBUTE_ACCESS,
        _FILE_SHARE_READ,
        None,
        _fs._OPEN_EXISTING,
        _fs._FILE_FLAG_BACKUP_SEMANTICS | _fs._FILE_FLAG_OPEN_REPARSE_POINT,
        None,
    )
    if handle is None or handle == _fs._INVALID_HANDLE_VALUE:
        raise BaselineStoreError(
            f"cannot read back {label}: winerror={ctypes.get_last_error()}"
        )
    try:
        attributes, _ = _fs._attribute_tag(handle, path)
        if attributes & _fs._REPARSE_POINT:
            raise BaselineStoreError(f"{label} became a reparse point")
        if attributes & _fs._FILE_ATTRIBUTE_DIRECTORY:
            raise BaselineStoreError(f"{label} is not a regular file")
        identity = _fs._file_id(handle, path)
        if identity != expected_identity:
            raise BaselineStoreError(f"{label} read-back object identity mismatch")
    except BaseException:
        _fs._close_handle(handle)
        raise
    return handle


def _read_file_handle(handle: int, label: str) -> bytes:
    kernel = _fs._kernel()
    chunks: list[bytes] = []
    buffer = ctypes.create_string_buffer(_READ_CHUNK)
    while True:
        received = ctypes.c_uint32(0)
        ok = kernel.ReadFile(
            ctypes.c_void_p(handle), buffer, _READ_CHUNK, ctypes.byref(received), None,
        )
        if not ok:
            error = ctypes.get_last_error()
            if error == _fs._ERROR_HANDLE_EOF:
                break
            raise BaselineStoreError(f"cannot read {label}: winerror={error}")
        if received.value == 0:
            break
        chunks.append(buffer.raw[:received.value])
    return b"".join(chunks)


def _close_quietly(handles: list[int]) -> None:
    while handles:
        handle = handles.pop()
        try:
            _fs._close_handle(handle)
        except OSError:
            pass


def _cleanup_unpublished_directory(
    directory_path: str, baseline_final: str | None,
) -> None:
    base = baseline_final if baseline_final is not None else directory_path
    if baseline_final is not None:
        for name in ("record.json", "manifest.json", "record.json.tmp", "manifest.json.tmp"):
            try:
                os.unlink(_fs._child_path(base, name))
            except FileNotFoundError:
                pass
            except OSError:
                pass
    try:
        os.rmdir(base)
    except OSError:
        pass


def _publish_baseline(
    namespace: _StoreNamespace,
    baseline_id: str,
    manifest: dict[str, Any],
    record: dict[str, Any],
) -> tuple[Path, Path]:
    baseline_dir_path = _fs._child_path(namespace.final_path(), baseline_id)
    try:
        os.mkdir(baseline_dir_path)
    except OSError as exc:
        raise BaselineStoreError(f"cannot create baseline directory: {exc}") from exc

    baseline_handle: int | None = None
    baseline_final: str | None = None
    read_handles: list[int] = []
    try:
        try:
            opened = _fs._open_component(baseline_dir_path, "baseline directory")
        except CaptureError as exc:
            raise BaselineStoreError(f"baseline directory is unsafe: {exc}") from exc
        assert opened is not None
        baseline_handle, baseline_identity = opened
        if baseline_identity == namespace.workspace_identity:
            raise BaselineStoreError("baseline store must be outside the scanned workspace")
        if baseline_identity[0] != namespace.store_identity[0]:
            raise BaselineStoreError("baseline directory is not on the baseline store volume")
        try:
            baseline_final = _fs._final_path(baseline_handle, "baseline directory")
        except CaptureError as exc:
            raise BaselineStoreError(f"baseline directory has no usable final path: {exc}") from exc
        if not baseline_final.startswith("\\\\?\\") or baseline_final.startswith("\\\\?\\UNC\\"):
            raise BaselineStoreError(
                f"baseline directory has an unexpected final path form: {baseline_final}"
            )
        baseline_dos = baseline_final[len("\\\\?\\"):]
        manifest_path = Path(baseline_dos) / "manifest.json"
        record_path = Path(baseline_dos) / "record.json"
        expected_digest = manifest_digest(manifest)

        manifest_tmp = _fs._child_path(baseline_final, "manifest.json.tmp")
        manifest_final = _fs._child_path(baseline_final, "manifest.json")
        manifest_identity = _write_pinned_file(
            manifest_tmp, canonical_bytes(manifest), "baseline manifest",
        )
        os.rename(manifest_tmp, manifest_final)
        manifest_handle = _open_verified_read_file(
            manifest_final, "baseline manifest", manifest_identity,
        )
        read_handles.append(manifest_handle)
        loaded_manifest = validate_manifest(parse_json_document(
            _read_file_handle(manifest_handle, "baseline manifest"), manifest_final,
        ))
        if manifest_digest(loaded_manifest) != expected_digest or loaded_manifest != manifest:
            raise BaselineStoreError("manifest read-back value or digest mismatch")

        record_tmp = _fs._child_path(baseline_final, "record.json.tmp")
        record_final = _fs._child_path(baseline_final, "record.json")
        record_identity = _write_pinned_file(
            record_tmp, canonical_bytes(record), "baseline record",
        )
        os.rename(record_tmp, record_final)
        record_handle = _open_verified_read_file(
            record_final, "baseline record", record_identity,
        )
        read_handles.append(record_handle)
        loaded_record = validate_baseline_record(parse_json_document(
            _read_file_handle(record_handle, "baseline record"), record_final,
        ))
        validate_baseline_binding(loaded_record, loaded_manifest, expected_digest)
        if loaded_record != record or loaded_manifest != manifest:
            raise BaselineStoreError("baseline read-back value mismatch")

        loaded_record_text, loaded_manifest_text = load_baseline(record_path)
        if loaded_record_text != record or loaded_manifest_text != manifest:
            raise BaselineStoreError("baseline read-back value mismatch")
        for handle, expected, path, label in (
            (manifest_handle, manifest_identity, manifest_final, "baseline manifest"),
            (record_handle, record_identity, record_final, "baseline record"),
        ):
            attributes, _ = _fs._attribute_tag(handle, path)
            if attributes & _fs._REPARSE_POINT or _fs._file_id(handle, path) != expected:
                raise BaselineStoreError(f"{label} read-back object identity changed")
        namespace.verify()
        return manifest_path, record_path
    except BaseException:
        _close_quietly(read_handles)
        if baseline_handle is not None:
            try:
                _fs._close_handle(baseline_handle)
            except OSError:
                pass
            baseline_handle = None
        _cleanup_unpublished_directory(baseline_dir_path, baseline_final)
        raise
    finally:
        _close_quietly(read_handles)
        if baseline_handle is not None:
            try:
                _fs._close_handle(baseline_handle)
            except OSError:
                pass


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
        namespace = _StoreNamespace(store, context.identity)
        published = False
        try:
            namespace.open_existing()
            captured = capture_workspace(context, scope, capture, provenance)
            manifest = captured.manifest
            digest = manifest_digest(manifest)
            baseline_id = "bl-" + uuid.uuid4().hex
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
            namespace.ensure_complete()
            manifest_path, record_path = _publish_baseline(
                namespace, baseline_id, manifest, record,
            )
            published = True
            return BaselineCreationResult(record, record_path, manifest_path)
        except AprivError:
            raise
        except OSError as exc:
            raise BaselineStoreError(f"cannot save and read back baseline: {exc}") from exc
        finally:
            namespace.close()
            if not published:
                namespace.remove_created_components()
