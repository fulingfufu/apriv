"""Validate reports against the apriv-report/0.1 contract without third-party dependencies.

The JSON Schema file packaged as ``apriv/apriv-report-0.1.schema.json`` is the
structural contract. This module loads it through ``importlib.resources``,
evaluates the subset of JSON Schema used by that file, and then checks
cross-field rules that standard JSON Schema cannot express, notably reason
ordering and first-element ``result_reason`` equality.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib import resources
from typing import Any

from .baseline import (
    BaselineStoreError,
    validate_baseline_binding,
    validate_baseline_record,
)
from .canonical import canonical_bytes, sha256_prefixed
from .manifest import (
    ManifestValidationError,
    manifest_digest,
    scope_hash,
    validate_manifest,
)

REPORT_SCHEMA_ID = "apriv-report/0.1"
SCHEMA_NAME = "apriv-report-0.1.schema.json"
SUPPORTED_SCHEMA_KEYWORDS = frozenset({
    "$schema",
    "$id",
    "title",
    "description",
    "$defs",
    "$ref",
    "type",
    "const",
    "enum",
    "required",
    "properties",
    "additionalProperties",
    "items",
    "minItems",
    "maxItems",
    "uniqueItems",
    "minLength",
    "maxLength",
    "pattern",
    "minimum",
    "maximum",
    "allOf",
    "anyOf",
    "oneOf",
    "not",
    "if",
    "then",
    "else",
})

_V_REASONS = (
    "invalid_manifest",
    "schema_mismatch",
    "root_mismatch",
    "hash_algorithm",
    "scope_mismatch",
    "ambiguous",
)
_T_FIXED_REASONS = (
    "invalid_policy",
    "integrity_reference",
    "unsigned_baseline",
    "invariant_set",
    "invariant_set_unsupported",
)
_BASELINE_DIMENSION_NAMES = (
    "provenance",
    "capture_context",
    "integrity",
    "completeness",
    "relevance",
    "isolation",
    "freshness",
)
_P_REASONS = (
    "policy_provenance",
    "coverage_gap",
    "control_level",
    "isolation_level",
    "quiescence",
    "metadata_shortcut",
)
_V_REASON_SET = set(_V_REASONS)
_T_FIXED_REASON_SET = set(_T_FIXED_REASONS)
_P_REASON_SET = set(_P_REASONS)


class ReportSchemaError(ValueError):
    """Raised when a report does not satisfy the apriv-report/0.1 contract."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = tuple(errors)
        super().__init__("; ".join(errors))


def _scan_schema_node(schema: Any, path: str, errors: list[str]) -> None:
    if isinstance(schema, bool):
        return
    if not isinstance(schema, dict):
        errors.append(f"{path}: schema node must be an object or boolean")
        return
    for keyword in sorted(set(schema) - SUPPORTED_SCHEMA_KEYWORDS):
        errors.append(f"{path}: unsupported schema keyword {keyword!r}")

    for container in ("$defs", "properties"):
        if container not in schema:
            continue
        mapping = schema[container]
        if not isinstance(mapping, dict):
            errors.append(f"{path}/{container}: must be an object of schemas")
            continue
        for name, subschema in mapping.items():
            _scan_schema_node(
                subschema, f"{path}/{container}{_escape_path(name)}", errors
            )

    for keyword in ("additionalProperties", "items"):
        if keyword in schema and not isinstance(schema[keyword], bool):
            _scan_schema_node(schema[keyword], f"{path}/{keyword}", errors)

    for keyword in ("allOf", "anyOf", "oneOf"):
        if keyword not in schema:
            continue
        branches = schema[keyword]
        if not isinstance(branches, list):
            errors.append(f"{path}/{keyword}: must be an array of schemas")
            continue
        for index, subschema in enumerate(branches):
            _scan_schema_node(subschema, f"{path}/{keyword}/{index}", errors)

    for keyword in ("not", "if", "then", "else"):
        if keyword in schema:
            _scan_schema_node(schema[keyword], f"{path}/{keyword}", errors)


def validate_schema_document(schema: Any) -> None:
    """Reject schema documents containing unsupported or malformed keywords."""
    errors: list[str] = []
    _scan_schema_node(schema, "#", errors)
    if errors:
        raise ReportSchemaError(errors)


@lru_cache(maxsize=1)
def load_schema() -> dict[str, Any]:
    """Load and keyword-check the versioned report schema from package data."""
    schema_text = resources.files(__package__).joinpath(SCHEMA_NAME).read_text(
        encoding="utf-8"
    )
    schema = json.loads(schema_text)
    validate_schema_document(schema)
    return schema


def _json_equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left is right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, list):
        return len(left) == len(right) and all(
            _json_equal(a, b) for a, b in zip(left, right, strict=True)
        )
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            _json_equal(left[key], right[key]) for key in left
        )
    return left == right


def _matches_type(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    raise ValueError(f"unsupported schema type: {expected}")


def _resolve_pointer(root: dict[str, Any], reference: str) -> Any:
    if reference == "#":
        return root
    if not reference.startswith("#/"):
        raise ValueError(f"unsupported schema reference: {reference}")
    current: Any = root
    for raw in reference[2:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        current = current[token]
    return current


def _escape_path(part: str | int) -> str:
    text = str(part).replace("~", "~0").replace("/", "~1")
    return "/" + text


def _validate_node(
    value: Any,
    schema: Any,
    path: str,
    root: dict[str, Any],
    errors: list[str],
) -> None:
    if schema is True or schema == {}:
        return
    if schema is False:
        errors.append(f"{path}: schema rejects all values")
        return
    if not isinstance(schema, dict):
        raise ValueError("schema nodes must be objects or booleans")

    if "$ref" in schema:
        target = _resolve_pointer(root, schema["$ref"])
        _validate_node(value, target, path, root, errors)
        siblings = {key: item for key, item in schema.items() if key != "$ref"}
        if siblings:
            _validate_node(value, siblings, path, root, errors)
        return

    if "type" in schema:
        expected = schema["type"]
        options = expected if isinstance(expected, list) else [expected]
        if not any(_matches_type(value, option) for option in options):
            errors.append(
                f"{path}: expected type {'/'.join(options)}, got {type(value).__name__}"
            )
            return

    if "const" in schema and not _json_equal(value, schema["const"]):
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and not any(_json_equal(value, item) for item in schema["enum"]):
        errors.append(f"{path}: value {value!r} is not an allowed enum value")

    if isinstance(value, dict):
        required = schema.get("required", [])
        for name in required:
            if name not in value:
                errors.append(f"{path}: missing required field {name!r}")
        properties = schema.get("properties", {})
        for name, subschema in properties.items():
            if name in value:
                _validate_node(
                    value[name], subschema, path + _escape_path(name), root, errors
                )
        additional = schema.get("additionalProperties", True)
        for name in value:
            if name in properties:
                continue
            if additional is False:
                errors.append(f"{path}: unexpected field {name!r}")
            elif isinstance(additional, dict):
                _validate_node(
                    value[name], additional, path + _escape_path(name), root, errors
                )

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: expected at least {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: expected at most {schema['maxItems']} items")
        if schema.get("uniqueItems"):
            for index, item in enumerate(value):
                if any(_json_equal(item, earlier) for earlier in value[:index]):
                    errors.append(f"{path}: items must be unique")
                    break
        if "items" in schema:
            items = schema["items"]
            for index, item in enumerate(value):
                _validate_node(
                    item, items, f"{path}{_escape_path(index)}", root, errors
                )

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: string is shorter than {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: string is longer than {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{path}: string does not match pattern {schema['pattern']}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: number is less than {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: number is greater than {schema['maximum']}")

    if "allOf" in schema:
        for subschema in schema["allOf"]:
            _validate_node(value, subschema, path, root, errors)

    if "anyOf" in schema:
        if not any(
            not _collect_errors(value, subschema, path, root)
            for subschema in schema["anyOf"]
        ):
            errors.append(f"{path}: does not match any allowed schema")

    if "oneOf" in schema:
        matches = sum(
            not _collect_errors(value, subschema, path, root)
            for subschema in schema["oneOf"]
        )
        if matches != 1:
            errors.append(f"{path}: must match exactly one allowed schema (matched {matches})")

    if "not" in schema:
        if not _collect_errors(value, schema["not"], path, root):
            errors.append(f"{path}: matches a forbidden schema")

    if "if" in schema:
        condition_holds = not _collect_errors(value, schema["if"], path, root)
        branch = schema.get("then") if condition_holds else schema.get("else")
        if branch is not None:
            _validate_node(value, branch, path, root, errors)


def _collect_errors(
    value: Any,
    schema: Any,
    path: str,
    root: dict[str, Any],
) -> list[str]:
    errors: list[str] = []
    _validate_node(value, schema, path, root, errors)
    return errors


def _reason_key(token: str) -> tuple[int, int, bytes] | None:
    if token in _V_REASON_SET:
        return (0, _V_REASONS.index(token), b"")
    if token in _T_FIXED_REASON_SET:
        return (1, _T_FIXED_REASONS.index(token), b"")
    if token.startswith("baseline_dimension:"):
        name = token.partition(":")[2]
        if name in _BASELINE_DIMENSION_NAMES:
            return (1, len(_T_FIXED_REASONS), name.encode("utf-8"))
        return None
    if token in _P_REASON_SET:
        return (2, _P_REASONS.index(token), b"")
    return None


def _embedded_evidence_errors(report: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    baseline = report["baseline"]
    evidence = report["evidence"]
    evidence_baseline = evidence["baseline"]
    validated = baseline["validated"]
    record_digest = baseline["record_digest"]
    record_claimed = record_digest is not None
    if validated and record_digest is None:
        errors.append("/baseline/record_digest: validated baseline requires a record digest")
    manifest_claimed = (
        baseline["manifest_id"] is not None
        or baseline["manifest_digest"] is not None
    )
    need_record = validated or record_claimed
    need_manifest = validated or manifest_claimed

    record: Any = None
    record_valid = False
    if need_record:
        try:
            record = validate_baseline_record(evidence_baseline["record"])
            record_valid = True
        except (BaselineStoreError, ValueError) as exc:
            errors.append(f"/evidence/baseline/record: {exc}")
        if record_valid and (validated or record_claimed):
            if baseline["baseline_id"] != record["baseline_id"]:
                errors.append("/baseline/baseline_id: does not match embedded baseline record")
            if baseline["task_id"] != record["task_id"]:
                errors.append("/baseline/task_id: does not match embedded baseline record")
        if record_claimed and record_valid:
            try:
                actual_digest = sha256_prefixed(canonical_bytes(record))
            except ValueError as exc:
                errors.append(
                    f"/baseline/record_digest/value: cannot compute embedded baseline record digest: {exc}"
                )
            else:
                if record_digest["value"] != actual_digest:
                    errors.append(
                        "/baseline/record_digest/value: does not match embedded baseline record digest"
                    )

    manifest: Any = None
    manifest_valid = False
    digest = ""
    manifest_root_hash = ""
    manifest_scope_hash = ""
    if need_manifest:
        try:
            manifest = evidence_baseline["manifest"]
            if manifest is None:
                raise ManifestValidationError("embedded baseline manifest is required")
            validate_manifest(manifest)
            digest = manifest_digest(manifest)
            manifest_root_hash = manifest["root_hash"]
            manifest_scope_hash = scope_hash(manifest["scope"])
            manifest_valid = True
        except (ManifestValidationError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"/evidence/baseline/manifest: {exc}")
        if manifest_valid and (validated or manifest_claimed):
            if baseline["manifest_id"] != digest:
                errors.append("/baseline/manifest_id: does not match embedded manifest digest")
            if baseline["manifest_digest"] != digest:
                errors.append("/baseline/manifest_digest: does not match embedded manifest")
            if baseline["root_hash"] != manifest_root_hash:
                errors.append("/baseline/root_hash: does not match embedded manifest")
            if baseline["scope_hash"] != manifest_scope_hash:
                errors.append("/baseline/scope_hash: does not match embedded manifest scope")

    if validated and record_valid and manifest_valid:
        try:
            validate_baseline_binding(record, manifest, digest)
        except (BaselineStoreError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"/evidence/baseline: {exc}")

    observed = report["observed"]
    evidence_observed = evidence["observed"]
    performed = report["comparison"]["performed"]
    observed_claimed = (
        observed["manifest_id"] is not None
        or observed["manifest_digest"] is not None
    )
    observed_refs_nonnull = any(
        observed[name] is not None
        for name in ("manifest_id", "manifest_digest", "root_hash", "scope_hash")
    )
    if evidence_observed is None:
        if performed:
            errors.append(
                "/evidence/observed: comparison performed requires an embedded observed manifest"
            )
        elif observed_refs_nonnull:
            errors.append(
                "/evidence/observed: observed references require an embedded observed manifest"
            )
    elif performed or observed_claimed:
        observed_valid = False
        observed_manifest: Any = evidence_observed["manifest"]
        observed_digest = ""
        observed_root_hash = ""
        observed_scope_hash = ""
        try:
            validate_manifest(observed_manifest)
            observed_digest = manifest_digest(observed_manifest)
            observed_root_hash = observed_manifest["root_hash"]
            observed_scope_hash = scope_hash(observed_manifest["scope"])
            observed_valid = True
        except (ManifestValidationError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"/evidence/observed/manifest: {exc}")
        if observed_valid:
            if observed["manifest_id"] != observed_digest:
                errors.append("/observed/manifest_id: does not match embedded observed manifest digest")
            if observed["manifest_digest"] != observed_digest:
                errors.append("/observed/manifest_digest: does not match embedded observed manifest")
            if observed["root_hash"] != observed_root_hash:
                errors.append("/observed/root_hash: does not match embedded observed manifest")
            if observed["scope_hash"] != observed_scope_hash:
                errors.append("/observed/scope_hash: does not match embedded observed manifest scope")
    return errors


def _semantic_errors(report: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    reasons = report["result_reasons"]
    result = report["result"]
    result_reason = report["result_reason"]
    comparison = report["comparison"]
    performed = comparison["performed"]
    outcome = comparison["outcome"]

    for token in reasons:
        if _reason_key(token) is None:
            errors.append(f"/result_reasons: unknown reason token {token!r}")
    keys = [_reason_key(token) for token in reasons]
    if all(key is not None for key in keys):
        for index in range(1, len(keys)):
            if keys[index - 1] >= keys[index]:
                errors.append(
                    "/result_reasons: reasons are not in MANIFEST section 11.2 order"
                )
                break

    if result == "PASS":
        if reasons:
            errors.append("/result_reasons: PASS must have an empty reason array")
        if result_reason is not None:
            errors.append("/result_reason: PASS must have a null result_reason")
    elif result == "UNKNOWN":
        if not reasons:
            errors.append("/result_reasons: UNKNOWN must have a non-empty reason array")
        elif result_reason != reasons[0]:
            errors.append("/result_reason: UNKNOWN result_reason must equal the first reason")
    elif result == "DRIFT":
        if reasons and result_reason != reasons[0]:
            errors.append("/result_reason: DRIFT result_reason must equal the first reason")
        if not reasons and result_reason is not None:
            errors.append("/result_reason: DRIFT with no reasons must have a null result_reason")
    if reasons and result_reason != reasons[0]:
        # Avoid a duplicate message for UNKNOWN/DRIFT when the specific check ran.
        if result not in ("UNKNOWN", "DRIFT"):
            errors.append("/result_reason: must equal the first element of result_reasons")
    if not reasons and result_reason is not None and result != "DRIFT":
        errors.append("/result_reason: must be null when result_reasons is empty")

    valid_tokens = [token for token in reasons if _reason_key(token) is not None]
    has_v = any(token in _V_REASON_SET for token in valid_tokens)
    has_t = any(
        token in _T_FIXED_REASON_SET
        or token.startswith("baseline_dimension:")
        for token in valid_tokens
    )
    has_p = any(token in _P_REASON_SET for token in valid_tokens)

    if has_v and (performed or outcome != "NOT_PERFORMED"):
        errors.append(
            "/comparison: V-class reasons require performed=false and outcome=NOT_PERFORMED"
        )
    if not performed and not has_v:
        errors.append(
            "/result_reasons: NOT_PERFORMED requires at least one V-class reason"
        )
    if not performed and has_v and outcome != "NOT_PERFORMED":
        errors.append("/comparison: NOT_PERFORMED is required when V-class reasons are present")
    if performed and has_v:
        errors.append("/comparison: comparison cannot run when V-class reasons are present")

    expected_diagnostic = performed and has_t
    if report["diagnostic_only"] != expected_diagnostic:
        errors.append(
            "/diagnostic_only: must be true exactly when comparison ran and a T-class reason is present"
        )
    if performed and has_t and result != "UNKNOWN":
        errors.append("/result: a performed comparison with T-class reasons must be UNKNOWN")
    if performed and not has_t:
        if report["discrepancies"]:
            if result != "DRIFT":
                errors.append(
                    "/result: a performed comparison with discrepancies and no T-class reasons must be DRIFT"
                )
        elif report["coverage_gaps"]:
            if result != "UNKNOWN":
                errors.append(
                    "/result: a performed comparison with coverage gaps and no T-class reasons must be UNKNOWN"
                )
    if report["diagnostic_only"] and result != "UNKNOWN":
        errors.append("/result: diagnostic_only reports must be UNKNOWN")

    if result == "DRIFT":
        if has_v or has_t:
            errors.append("/result_reasons: DRIFT cannot carry V-class or T-class reasons")
        if outcome != "DIFFERENCES" or not report["discrepancies"]:
            errors.append("/result: DRIFT requires a completed DIFFERENCES comparison")
    if result == "PASS":
        if has_v or has_t or has_p:
            errors.append("/result_reasons: PASS cannot carry any reason token")
        if outcome != "MATCH" or report["discrepancies"] or report["coverage_gaps"]:
            errors.append("/result: PASS requires MATCH with no discrepancies or coverage gaps")

    has_gap_token = "coverage_gap" in valid_tokens
    if bool(report["coverage_gaps"]) != has_gap_token:
        errors.append(
            "/result_reasons: coverage_gap token must appear exactly when coverage_gaps is non-empty"
        )

    for collection_name in ("discrepancies", "coverage_gaps"):
        for index, record in enumerate(report[collection_name]):
            record_path = f"/{collection_name}/{index}"
            for side in ("baseline", "observed"):
                entry = record[side]
                if isinstance(entry, dict) and entry.get("p") != record["p"]:
                    errors.append(
                        f"{record_path}/{side}/p: entry path must equal record path"
                    )
    errors.extend(_embedded_evidence_errors(report))
    return errors


def report_errors(report: Any) -> list[str]:
    """Return all contract violations for a report object."""
    schema = load_schema()
    validate_schema_document(schema)
    errors = _collect_errors(report, schema, "", schema)
    if not errors and isinstance(report, dict):
        errors = _semantic_errors(report)
    return errors


def validate_report(report: Any) -> None:
    """Raise ReportSchemaError unless the report satisfies apriv-report/0.1."""
    errors = report_errors(report)
    if errors:
        raise ReportSchemaError(errors)
