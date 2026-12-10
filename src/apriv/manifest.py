"""Manifest construction, strict validation, and deterministic digests."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .canonical import canonical_bytes, sha256_prefixed
from .models import ManifestValidationError

_SCHEMA = "apriv-manifest/0.1"
_DOMAIN = "workspace-fs"
_HASH_PATTERN = re.compile(r"sha256:[0-9a-f]{64}\Z")
_TOP_FIELDS = {
    "schema", "domain", "scope", "capture", "hash_alg", "entries",
    "root_hash", "provenance",
}
_SCOPE_FIELDS = {
    "root_id", "recovery_point_id", "expect_empty_root", "follow_symlinks",
    "case", "normalize", "ignore", "ignore_mode",
}
_CAPTURE_FIELDS = {
    "started_at", "finished_at", "time_source", "quiescence", "adapter",
    "adapter_version",
}
_TIME_FIELDS = {"kind", "identity", "resolution", "deviation"}
_PROVENANCE_FIELDS = {"provider", "identity", "policy_id"}
_ENTRY_FIELDS = {"p", "t", "s", "h", "lt", "obs", "m"}
_OBS_VALUES = {"denied", "io_error", "vanished"}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ManifestValidationError(message)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_path(path: Any) -> bool:
    if not isinstance(path, str) or not path:
        return False
    try:
        path.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        return False
    if path.startswith(("./", "/")) or path.endswith("/") or "//" in path:
        return False
    return all(segment not in {"", ".", ".."} for segment in path.split("/"))


def _validate_scope(scope: Any) -> None:
    _require(isinstance(scope, dict), "scope must be an object")
    _require(set(scope) == _SCOPE_FIELDS, "scope fields do not match apriv-manifest/0.1")
    for name in ("root_id", "recovery_point_id"):
        _require(isinstance(scope[name], str) and bool(scope[name]), f"scope.{name} must be non-empty")
    _require(isinstance(scope["expect_empty_root"], bool), "expect_empty_root must be boolean")
    _require(scope["follow_symlinks"] is False, "follow_symlinks must be false")
    _require(scope["case"] in {"sensitive", "insensitive-preserving"}, "invalid case mode")
    _require(scope["normalize"] in {"none", "nfc"}, "invalid normalization mode")
    _require(isinstance(scope["ignore"], list), "ignore must be an array")
    _require(all(isinstance(item, str) for item in scope["ignore"]), "ignore patterns must be strings")
    _require(scope["ignore_mode"] == "glob-v1", "ignore_mode must be glob-v1")


def _validate_capture(capture: Any) -> None:
    _require(isinstance(capture, dict), "capture must be an object")
    _require(set(capture) == _CAPTURE_FIELDS, "capture fields do not match apriv-manifest/0.1")
    for name in ("started_at", "finished_at", "adapter", "adapter_version"):
        _require(isinstance(capture[name], str) and bool(capture[name]), f"capture.{name} must be non-empty")
    _require(capture["quiescence"] in {"QUIESCENT", "BUSY", "UNKNOWN"}, "invalid quiescence")
    time_source = capture["time_source"]
    _require(isinstance(time_source, dict) and set(time_source) == _TIME_FIELDS, "invalid time_source")
    _require(time_source["kind"] in {"local", "external"}, "invalid time source kind")
    for name in ("identity", "resolution", "deviation"):
        _require(isinstance(time_source[name], str) and bool(time_source[name]), f"time_source.{name} must be non-empty")


def _validate_entries(entries: Any, expect_empty_root: bool) -> None:
    _require(isinstance(entries, list), "entries must be an array")
    _require(bool(entries) or expect_empty_root, "empty entries require expect_empty_root=true")
    previous: bytes | None = None
    for entry in entries:
        _require(isinstance(entry, dict), "entry must be an object")
        _require(set(entry) <= _ENTRY_FIELDS, "unknown entry field")
        _require(_valid_path(entry.get("p")), "invalid entry path")
        _require(entry.get("t") in {"f", "d", "l", "o"}, "invalid entry type")
        path_bytes = entry["p"].encode("utf-8")
        _require(previous is None or previous < path_bytes, "entries must be sorted with unique paths")
        previous = path_bytes
        if "obs" in entry:
            _require(entry["obs"] in _OBS_VALUES, "invalid observation error")
        if "m" in entry:
            _require(_is_int(entry["m"]), "mtime must be an integer")
        kind = entry["t"]
        if kind == "f":
            _require(_is_int(entry.get("s")) and entry["s"] >= 0, "file size must be non-negative")
            has_hash = "h" in entry
            has_obs = "obs" in entry
            _require(has_hash != has_obs, "file requires exactly one of h or obs")
            if has_hash:
                _require(isinstance(entry["h"], str) and _HASH_PATTERN.fullmatch(entry["h"]) is not None, "invalid file hash")
        else:
            _require("s" not in entry and "h" not in entry, "non-file contains file fields")
            if kind == "l":
                _require(isinstance(entry.get("lt"), str), "symlink requires a target string")
            else:
                _require("lt" not in entry, "only symlinks may contain lt")


def scope_hash(scope: dict[str, Any]) -> str:
    _validate_scope(scope)
    return sha256_prefixed(canonical_bytes(scope))


def _projection_entry(entry: dict[str, Any]) -> dict[str, Any]:
    kind = entry["t"]
    if kind == "f":
        names = ("p", "t", "s", "obs") if "obs" in entry else ("p", "t", "s", "h")
        return {name: entry[name] for name in names}
    if kind == "l":
        return {"p": entry["p"], "t": "l", "lt": entry["lt"]}
    return {"p": entry["p"], "t": kind}


def root_hash(scope: dict[str, Any], entries: list[dict[str, Any]]) -> str:
    _validate_entries(entries, scope["expect_empty_root"])
    projection = {
        "domain": _DOMAIN,
        "entries": [_projection_entry(entry) for entry in entries],
        "scope_hash": scope_hash(scope),
        "schema": _SCHEMA,
    }
    return sha256_prefixed(canonical_bytes(projection))


def build_manifest(
    scope: dict[str, Any],
    capture: dict[str, Any],
    entries: list[dict[str, Any]],
    provenance: dict[str, Any],
) -> dict[str, Any]:
    _validate_scope(scope)
    _validate_capture(capture)
    _validate_entries(entries, scope["expect_empty_root"])
    _require(isinstance(provenance, dict) and set(provenance) == _PROVENANCE_FIELDS, "invalid provenance")
    _require(all(isinstance(provenance[name], str) and bool(provenance[name]) for name in _PROVENANCE_FIELDS), "provenance values must be non-empty")
    return {
        "schema": _SCHEMA,
        "domain": _DOMAIN,
        "scope": scope,
        "capture": capture,
        "hash_alg": "sha256",
        "entries": entries,
        "root_hash": root_hash(scope, entries),
        "provenance": provenance,
    }


def validate_manifest(value: Any) -> dict[str, Any]:
    _require(isinstance(value, dict), "manifest must be an object")
    _require(set(value) == _TOP_FIELDS, "manifest fields do not match apriv-manifest/0.1")
    _require(value["schema"] == _SCHEMA, "unsupported manifest schema")
    _require(value["domain"] == _DOMAIN, "unsupported manifest domain")
    _require(value["hash_alg"] == "sha256", "only sha256 is supported")
    _validate_scope(value["scope"])
    _validate_capture(value["capture"])
    _validate_entries(value["entries"], value["scope"]["expect_empty_root"])
    provenance = value["provenance"]
    _require(isinstance(provenance, dict) and set(provenance) == _PROVENANCE_FIELDS, "invalid provenance")
    _require(all(isinstance(provenance[name], str) and bool(provenance[name]) for name in _PROVENANCE_FIELDS), "provenance values must be non-empty")
    _require(isinstance(value["root_hash"], str), "root_hash must be a string")
    _require(value["root_hash"] == root_hash(value["scope"], value["entries"]), "root_hash mismatch")
    return value


def manifest_digest(value: dict[str, Any]) -> str:
    validate_manifest(value)
    return sha256_prefixed(canonical_bytes(value))


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ManifestValidationError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def load_json_document(path: Path) -> Any:
    try:
        text = path.read_bytes().decode("utf-8", errors="strict")
        return json.loads(text, object_pairs_hook=_unique_object)
    except ManifestValidationError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ManifestValidationError(f"cannot read JSON document {path}: {exc}") from exc


def load_manifest(path: Path) -> dict[str, Any]:
    return validate_manifest(load_json_document(path))
