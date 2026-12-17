"""Verification policy instances from POLICY.md."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .models import AprivError

POLICY_SCHEMA_V01 = "apriv-policy/0.1"
POLICY_SCHEMA_V02 = "apriv-policy/0.2"
POLICY_SCHEMA = POLICY_SCHEMA_V01
REQUIRE_SUBSTANTIATED_INDEPENDENCE = "require_substantiated_independence"
POLICY_FIELDS_V01 = (
    "schema",
    "policy_id",
    "version",
    "author",
    "author_relation",
    "required_baseline_dimensions",
    "min_control_level",
    "min_isolation_level",
    "max_coverage_gaps",
    "allow_unsigned_baseline",
    "require_quiescent",
    "require_recovery_point",
    "require_protected_integrity_reference",
    "allow_self_authored_pass",
    "invariant_set",
    "freshness_window_seconds",
    "hash_algorithms",
    "allow_metadata_shortcut",
    "time_source_outside_boundary_required",
)
POLICY_FIELDS_V02 = POLICY_FIELDS_V01 + (REQUIRE_SUBSTANTIATED_INDEPENDENCE,)
POLICY_FIELDS = POLICY_FIELDS_V01
AUTHOR_FIELDS = ("identity", "kind")
AUTHOR_KINDS = ("specification", "user", "host", "vendor", "agent", "adapter")
AUTHOR_RELATIONS = ("outside_evaluated", "host_of_evaluated", "evaluated_party", "unknown")
BASELINE_DIMENSIONS = (
    "provenance",
    "capture_context",
    "integrity",
    "completeness",
    "relevance",
    "isolation",
    "freshness",
)
CONTROL_LEVELS = ("C0", "C1", "C2", "C3")
ISOLATION_LEVELS = ("I0", "I1", "I2")
INVARIANT_SETS = ("domain_default", "explicit", "both")

INVALID_POLICY_PLACEHOLDER = "invalid-policy"

_DEFAULT_FIELDS_RELIED_ON = [
    "allow_unsigned_baseline", "hash_algorithms", "min_control_level", "min_isolation_level",
    "require_protected_integrity_reference", "require_quiescent", "require_recovery_point",
    "required_baseline_dimensions",
]
_CUSTOM_ADDITIONAL_FIELDS_RELIED_ON = [
    "allow_metadata_shortcut", "allow_self_authored_pass", "author_relation",
    "freshness_window_seconds", "invariant_set", "time_source_outside_boundary_required",
]


class PolicyFileError(AprivError):
    """An operational failure while reading or parsing a policy file."""


class PolicyValidationError(AprivError, ValueError):
    """A JSON value that does not satisfy POLICY.md section 3."""

    def __init__(self, errors: list[str], document: Any = None) -> None:
        self.errors = tuple(errors)
        self.document = document
        super().__init__("; ".join(errors))


def default_policy() -> dict[str, Any]:
    """Return the complete, unmodified default policy for a verification."""
    return {
        "schema": "apriv-policy/0.1",
        "policy_id": "apriv-default",
        "version": "0.1.0",
        "author": {"identity": "APRIV project", "kind": "specification"},
        "author_relation": "outside_evaluated",
        "required_baseline_dimensions": [
            "provenance", "capture_context", "integrity", "completeness", "relevance",
        ],
        "min_control_level": "C2",
        "min_isolation_level": "I1",
        "max_coverage_gaps": 0,
        "allow_unsigned_baseline": False,
        "require_quiescent": True,
        "require_recovery_point": True,
        "require_protected_integrity_reference": True,
        "allow_self_authored_pass": False,
        "invariant_set": "domain_default",
        "freshness_window_seconds": None,
        "hash_algorithms": ["sha256"],
        "allow_metadata_shortcut": False,
        "time_source_outside_boundary_required": True,
    }


def policy_errors(value: Any) -> list[str]:
    """Return all POLICY.md section 3 violations for a parsed JSON value."""
    errors: list[str] = []
    if not isinstance(value, dict):
        return ["policy must be a JSON object"]

    schema = value.get("schema")
    if schema == POLICY_SCHEMA_V01:
        fields = POLICY_FIELDS_V01
    elif schema == POLICY_SCHEMA_V02:
        fields = POLICY_FIELDS_V02
    else:
        errors.append(
            f"schema must be {POLICY_SCHEMA_V01!r} or {POLICY_SCHEMA_V02!r}"
        )
        fields = POLICY_FIELDS_V02 if REQUIRE_SUBSTANTIATED_INDEPENDENCE in value else POLICY_FIELDS_V01

    missing = [field for field in fields if field not in value]
    extra = sorted(field for field in value if field not in fields)
    if missing:
        errors.append(f"missing required field(s): {', '.join(missing)}")
    if extra:
        errors.append(f"unexpected field(s): {', '.join(extra)}")

    for field in ("policy_id", "version"):
        if field in value and not (isinstance(value[field], str) and value[field]):
            errors.append(f"{field} must be a non-empty string")

    if "author" in value:
        author = value["author"]
        if not isinstance(author, dict):
            errors.append("author must be an object")
        else:
            author_missing = [field for field in AUTHOR_FIELDS if field not in author]
            author_extra = sorted(field for field in author if field not in AUTHOR_FIELDS)
            if author_missing:
                errors.append(f"author missing required field(s): {', '.join(author_missing)}")
            if author_extra:
                errors.append(f"author has unexpected field(s): {', '.join(author_extra)}")
            if "identity" in author and not (
                isinstance(author["identity"], str) and author["identity"]
            ):
                errors.append("author.identity must be a non-empty string")
            if "kind" in author and author["kind"] not in AUTHOR_KINDS:
                errors.append(f"author.kind must be one of {', '.join(AUTHOR_KINDS)}")

    if "author_relation" in value and value["author_relation"] not in AUTHOR_RELATIONS:
        errors.append(f"author_relation must be one of {', '.join(AUTHOR_RELATIONS)}")

    if "required_baseline_dimensions" in value:
        dimensions = value["required_baseline_dimensions"]
        if not isinstance(dimensions, list):
            errors.append("required_baseline_dimensions must be an array")
        else:
            seen: set[str] = set()
            for dimension in dimensions:
                if not isinstance(dimension, str) or dimension not in BASELINE_DIMENSIONS:
                    errors.append(
                        f"required_baseline_dimensions contains invalid value {dimension!r}"
                    )
                    continue
                if dimension in seen:
                    errors.append(
                        f"required_baseline_dimensions contains duplicate value {dimension!r}"
                    )
                seen.add(dimension)

    if "min_control_level" in value and value["min_control_level"] not in CONTROL_LEVELS:
        errors.append(f"min_control_level must be one of {', '.join(CONTROL_LEVELS)}")
    if "min_isolation_level" in value and value["min_isolation_level"] not in ISOLATION_LEVELS:
        errors.append(f"min_isolation_level must be one of {', '.join(ISOLATION_LEVELS)}")

    if "max_coverage_gaps" in value:
        gaps = value["max_coverage_gaps"]
        if not (isinstance(gaps, int) and not isinstance(gaps, bool) and gaps == 0):
            errors.append("max_coverage_gaps must be the integer 0")

    for field in (
        "allow_unsigned_baseline",
        "require_quiescent",
        "require_recovery_point",
        "require_protected_integrity_reference",
        "allow_self_authored_pass",
        "allow_metadata_shortcut",
        "time_source_outside_boundary_required",
        REQUIRE_SUBSTANTIATED_INDEPENDENCE,
    ):
        if field in value and not isinstance(value[field], bool):
            errors.append(f"{field} must be a boolean")

    if "invariant_set" in value and value["invariant_set"] not in INVARIANT_SETS:
        errors.append(f"invariant_set must be one of {', '.join(INVARIANT_SETS)}")

    if "freshness_window_seconds" in value:
        window = value["freshness_window_seconds"]
        if window is not None and not (
            isinstance(window, int) and not isinstance(window, bool) and window > 0
        ):
            errors.append("freshness_window_seconds must be a positive integer or null")

    if "hash_algorithms" in value and value["hash_algorithms"] != ["sha256"]:
        errors.append('hash_algorithms must be ["sha256"]')

    return errors


def validate_policy(value: Any) -> dict[str, Any]:
    """Return the validated policy object or raise PolicyValidationError."""
    errors = policy_errors(value)
    if errors:
        raise PolicyValidationError(errors, value)
    return value


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant: {value}")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def load_policy(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Load a policy file: I/O and JSON errors are operational, schema errors are not."""
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        raise PolicyFileError(f"cannot read policy file {path}: {exc}") from exc
    try:
        document = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_json_constant,
        )
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise PolicyFileError(f"invalid JSON policy file {path}: {exc}") from exc
    return validate_policy(document)


def policy_report_fields(document: Any, *, valid: bool) -> tuple[dict[str, Any], list[str]]:
    """Return schema-safe policy metadata and the names of substituted fields.

    A valid instance is copied verbatim. For an invalid JSON value, each
    field that is individually usable is copied verbatim; only missing or
    ill-typed fields receive placeholders, and those field names are returned
    so the report can disclose the substitution.
    """
    if valid:
        return {
            "policy_id": document["policy_id"],
            "version": document["version"],
            "author": document["author"],
            "author_relation": document["author_relation"],
        }, []

    raw = document if isinstance(document, dict) else {}
    substituted: list[str] = []

    def copy_string(field: str, placeholder: str) -> str:
        candidate = raw.get(field)
        if isinstance(candidate, str) and candidate:
            return candidate
        substituted.append(field)
        return placeholder

    policy_id = copy_string("policy_id", INVALID_POLICY_PLACEHOLDER)
    version = copy_string("version", INVALID_POLICY_PLACEHOLDER)

    raw_author = raw.get("author")
    author_source = raw_author if isinstance(raw_author, dict) else {}
    identity_raw = author_source.get("identity")
    if isinstance(identity_raw, str) and identity_raw:
        identity = identity_raw
    else:
        identity = INVALID_POLICY_PLACEHOLDER
        substituted.append("author.identity")
    kind_raw = author_source.get("kind")
    if isinstance(kind_raw, str) and kind_raw in AUTHOR_KINDS:
        kind = kind_raw
    else:
        # schema requires one of six enum values; "user" is the closest fit for
        # a file supplied on the command line, and the substitution is disclosed.
        kind = "user"
        substituted.append("author.kind")

    relation_raw = raw.get("author_relation")
    if isinstance(relation_raw, str) and relation_raw in AUTHOR_RELATIONS:
        author_relation = relation_raw
    else:
        author_relation = "unknown"
        substituted.append("author_relation")

    return {
        "policy_id": policy_id,
        "version": version,
        "author": {"identity": identity, "kind": kind},
        "author_relation": author_relation,
    }, sorted(set(substituted), key=str.encode)


def fields_relied_on(
    *, custom: bool, valid: bool, schema: str | None = None,
) -> list[str]:
    """Fields cited as relied on by a report."""
    if not valid:
        return []
    fields = list(_DEFAULT_FIELDS_RELIED_ON)
    if custom:
        fields.extend(_CUSTOM_ADDITIONAL_FIELDS_RELIED_ON)
    if schema == POLICY_SCHEMA_V02:
        fields.append(REQUIRE_SUBSTANTIATED_INDEPENDENCE)
    return fields


def _format_policy_value(value: Any) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    if isinstance(value, list):
        return "[" + ",".join(_format_policy_value(item) for item in value) + "]"
    return str(value)


def policy_relaxations(policy: dict[str, Any]) -> list[str]:
    """Return POLICY.md section 4 relaxation lines sorted by field name bytes."""
    default = default_policy()
    lines: list[tuple[str, str]] = []

    def add(field: str, actual: Any) -> None:
        default_value = default.get(field, True)
        line = (
            f"relaxed: {field} "
            f"{_format_policy_value(default_value)}\u2192{_format_policy_value(actual)}"
        )
        lines.append((field, line))

    default_dimensions = default["required_baseline_dimensions"]
    actual_dimensions = policy["required_baseline_dimensions"]
    if not set(default_dimensions).issubset(set(actual_dimensions)):
        add("required_baseline_dimensions", actual_dimensions)

    if CONTROL_LEVELS.index(policy["min_control_level"]) < CONTROL_LEVELS.index(
        default["min_control_level"]
    ):
        add("min_control_level", policy["min_control_level"])
    if ISOLATION_LEVELS.index(policy["min_isolation_level"]) < ISOLATION_LEVELS.index(
        default["min_isolation_level"]
    ):
        add("min_isolation_level", policy["min_isolation_level"])

    for field in (
        "allow_unsigned_baseline",
        "require_quiescent",
        "require_recovery_point",
        "require_protected_integrity_reference",
        "allow_self_authored_pass",
        "allow_metadata_shortcut",
        "time_source_outside_boundary_required",
    ):
        if policy[field] != default[field]:
            add(field, policy[field])

    if (
        policy.get("schema") == POLICY_SCHEMA_V02
        and policy.get(REQUIRE_SUBSTANTIATED_INDEPENDENCE) is False
    ):
        add(REQUIRE_SUBSTANTIATED_INDEPENDENCE, False)

    lines.sort(key=lambda item: item[0].encode("utf-8"))
    return [line for _, line in lines]
