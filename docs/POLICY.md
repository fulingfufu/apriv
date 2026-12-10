# APRIV Policy Schema — `policy/0.1`

**Version:** 0.1.0 (Draft)
**Status:** Specification only — policy enforcement does not exist yet; the verification chain that would apply these thresholds is not implemented
**Companion to:** `docs/SPEC.md` §6.10 and §10.1, `docs/MANIFEST.md` §11

> This document is normative and is published in English only. `SPEC.zh-CN.md` is a translation of the specification; this schema has no translation and English governs.

---

## 0. Why this document exists

The specification makes PASS conditional on a policy roughly fifteen times, and until this revision never defined what a policy is. That left every implementation to invent its own acceptance thresholds, so two conformant implementations could classify the same inputs differently.

A policy is the object that answers: which baseline trust dimensions are mandatory, which independence levels are acceptable, how much uncertainty may remain in a PASS, and whether an unsigned or self-authored baseline may ever support a PASS.

---

## 1. Instance

A policy instance is a JSON object with the fields defined in §2. It is validated before any verification runs.

```json
{
  "schema": "apriv-policy/0.1",
  "policy_id": "apriv-default",
  "version": "0.1.0",
  "author": {
    "identity": "APRIV project",
    "kind": "specification"
  },
  "author_relation": "outside_evaluated",
  "required_baseline_dimensions": [
    "provenance", "capture_context", "integrity", "completeness", "relevance"
  ],
  "min_control_level": "C2",
  "min_isolation_level": "I1",
  "max_coverage_gaps": 0,
  "allow_unsigned_baseline": false,
  "require_quiescent": true,
  "require_recovery_point": true,
  "require_protected_integrity_reference": true,
  "allow_self_authored_pass": false,
  "invariant_set": "domain_default",
  "freshness_window_seconds": null,
  "hash_algorithms": ["sha256"],
  "allow_metadata_shortcut": false,
  "time_source_outside_boundary_required": true
}
```

---

## 2. Fields

| Field | Type | Required | Meaning |
|---|---|---|---|
| `schema` | string | yes | Must be `apriv-policy/0.1`. |
| `policy_id` | string | yes | Stable identifier. Cited by every report. |
| `version` | string | yes | Instance version. Two instances of different versions are different policies. |
| `author.identity` | string | yes | Who defined the policy. |
| `author.kind` | enum | yes | `specification`, `user`, `host`, `vendor`, `agent`, `adapter`. |
| `author_relation` | enum | yes | `outside_evaluated`, `host_of_evaluated`, `evaluated_party`, `unknown`. |
| `required_baseline_dimensions` | array of enum | yes | Subset of `provenance`, `capture_context`, `integrity`, `completeness`, `relevance`, `isolation`, `freshness`. Each must be established per `SPEC.md` §7.2, or the result cannot be PASS. |
| `min_control_level` | enum | yes | `C0`–`C3`. A declared C below this value prevents PASS. |
| `min_isolation_level` | enum | yes | `I0`–`I2`. Same effect. |
| `max_coverage_gaps` | integer or `null` | yes | Maximum number of coverage gaps permitted in a PASS. `0` means none; `null` means any number is permitted. Any gap always appears in the report regardless. |
| `allow_unsigned_baseline` | boolean | yes | If `false`, a baseline whose integrity reference is not protected cannot support PASS (§8 of `MANIFEST.md`). An unsigned baseline with a protected expected `root_hash` is not prohibited merely because it has no digital signature. |
| `require_quiescent` | boolean | yes | If `true`, both manifests must declare `QUIESCENT`. |
| `require_recovery_point` | boolean | yes | If `true`, the baseline must declare a `recovery_point_id` accepted for this verification under this policy. Recovery-point acceptance is distinct from task association and from explicit baseline selection. |
| `require_protected_integrity_reference` | boolean | yes | If `true`, the expected `root_hash` value must be held outside the evaluated party's write path. |
| `allow_self_authored_pass` | boolean | yes | If `false`, a policy whose `author_relation` is `evaluated_party` cannot yield PASS. |
| `invariant_set` | enum | yes | `domain_default`, `explicit`, or `both`. Governs which invariant set is applied (§10 of `MANIFEST.md`). |
| `freshness_window_seconds` | integer or `null` | yes | When set, the baseline capture time must fall within this window before verification. `null` means freshness is not required. |
| `hash_algorithms` | array of string | yes | Permitted manifest hash algorithms. Version 0.1.0 permits `["sha256"]` only; any other value makes the policy invalid. |
| `allow_metadata_shortcut` | boolean | yes | If `true`, an implementation may skip hashing unchanged files by size and mtime, but must declare it and measure its false-negative rate (`SPEC.md` §14.2). |
| `time_source_outside_boundary_required` | boolean | yes | If `true`, timestamps taken inside the evaluated trust boundary cannot support ordering-dependent conclusions. |

---

## 3. Validation

A policy instance is valid only if all of the following hold:

- `schema` is exactly `apriv-policy/0.1`.
- Every required field is present. A missing field is an invalid policy; it must not be defaulted in place.
- No field not defined in §2 is present. Unknown fields make the policy invalid.
- Every enum value is one of the listed values. Case matters.
- `max_coverage_gaps` is a non-negative integer or `null`.
- `freshness_window_seconds` is a positive integer or `null`.
- `hash_algorithms` contains only values permitted for this schema version.

An invalid policy prevents any started verification from producing PASS. Once the baseline start precondition in `SPEC.md` §9 is satisfied, the result is UNKNOWN with the reason `invalid_policy`.

---

## 4. Default Policy

`apriv-default/0.1` is the instance shown in §1. It is the default when a verification declares no policy, but a verification that declares no policy must still record that the default was used.

Its choices are deliberately strict, because the alternative — a permissive default — would let an implementation reach PASS without establishing anything:

- `min_control_level: C2` and `min_isolation_level: I1` mean a self-reported result or a shared privilege domain cannot reach PASS.
- `allow_unsigned_baseline: false` and `require_protected_integrity_reference: true` require the expected `root_hash` to be protected. This covers the state projection only; capture and provenance metadata outside that projection are a known limitation and MUST NOT be described as protected by `root_hash` alone (`MANIFEST.md` §4.2 and §8).
- `max_coverage_gaps: 0` means an unreadable path blocks PASS rather than being averaged out.
- `allow_self_authored_pass: false` means a policy written by the evaluated party produces UNKNOWN for assurance purposes.

A stricter policy is permitted and is the normal way to raise assurance. A looser policy is permitted only if every relaxation is named in the report; a report that does not name it is non-conformant.

---

## 5. How PASS References Policy

Every PASS must cite the policy instance and the fields the conclusion depends on. No policy can waive the verification-start requirement for an explicitly selected, existing, saved, readable baseline, and no policy can create a baseline after capture has failed.

The following table is the binding mapping.

| Policy field | If not satisfied | Result |
|---|---|---|
| policy instance valid | — | `UNKNOWN`, reason `invalid_policy` |
| `author_relation` = `evaluated_party` and `allow_self_authored_pass: false` | PASS prohibited | `UNKNOWN`, reason `policy_provenance` |
| `required_baseline_dimensions` any unestablished | PASS prohibited | `UNKNOWN`, reason `baseline_dimension:<name>` |
| `require_recovery_point: true` and no accepted `recovery_point_id` | PASS prohibited | `UNKNOWN`, reason `relevance` |
| `freshness_window_seconds` set and capture older than window | PASS prohibited | `UNKNOWN`, reason `freshness` |
| `require_protected_integrity_reference: true` and reference unprotected | PASS prohibited | `UNKNOWN`, reason `integrity_reference` |
| `allow_unsigned_baseline: false` and manifest unsigned without a protected integrity reference | PASS prohibited | `UNKNOWN`, reason `unsigned_baseline` |
| declared C below `min_control_level` | PASS prohibited | `UNKNOWN`, reason `control_level` |
| declared I below `min_isolation_level` | PASS prohibited | `UNKNOWN`, reason `isolation_level` |
| `require_quiescent: true` and either manifest not `QUIESCENT` | PASS prohibited | `UNKNOWN`, reason `quiescence` |
| coverage gap count above `max_coverage_gaps` | PASS prohibited | `UNKNOWN`, reason `coverage_gap` |
| `invariant_set` conflicts with the set actually applied | PASS prohibited | `UNKNOWN`, reason `invariant_set` |
| `hash_algorithms` does not include the manifest's algorithm | PASS prohibited | `UNKNOWN`, reason `hash_algorithm` |
| `time_source_outside_boundary_required: true` and time source inside boundary | ordering-dependent conclusions limited | recorded limitation; PASS permitted only if no conclusion depends on ordering |
| `allow_metadata_shortcut: false` and a shortcut was used | PASS prohibited | `UNKNOWN`, reason `metadata_shortcut` |

This table exists so that two implementations can disagree only about evidence, never about what counts as acceptable.

---

## 6. Policy Identity and Integrity

`policy_digest` is `sha256` of the canonical serialization of the policy instance, using the same canonicalization rules as `MANIFEST.md` §5.

Every report cites `policy_id`, `version`, `policy_digest`, and the specific fields it relied on. A report that cites only an identifier cannot be checked against the policy that was used, and is therefore non-conformant.

Where the policy instance itself is stored outside the evaluated party's write path, that fact may be recorded as an additional assurance. Where it is not, the report must disclose that the policy could have been changed between definition and use.

---

## 7. Worked Instances

**Strict third-party assurance** — for a verification whose result will be relied on by someone other than the operator:

```json
{
  "schema": "apriv-policy/0.1",
  "policy_id": "strict-c3-i2",
  "version": "0.1.0",
  "author": { "identity": "[AUDIT OWNER]", "kind": "user" },
  "author_relation": "outside_evaluated",
  "required_baseline_dimensions": [
    "provenance", "capture_context", "integrity", "completeness",
    "relevance", "isolation", "freshness"
  ],
  "min_control_level": "C3",
  "min_isolation_level": "I2",
  "max_coverage_gaps": 0,
  "allow_unsigned_baseline": false,
  "require_quiescent": true,
  "require_recovery_point": true,
  "require_protected_integrity_reference": true,
  "allow_self_authored_pass": false,
  "invariant_set": "both",
  "freshness_window_seconds": 3600,
  "hash_algorithms": ["sha256"],
  "allow_metadata_shortcut": false,
  "time_source_outside_boundary_required": true
}
```

**Self-assessment** — a developer checking their own workspace, whose result is not presented as third-party assurance:

```json
{
  "schema": "apriv-policy/0.1",
  "policy_id": "self-check",
  "version": "0.1.0",
  "author": { "identity": "[OPERATOR]", "kind": "user" },
  "author_relation": "host_of_evaluated",
  "required_baseline_dimensions": ["integrity", "completeness", "relevance"],
  "min_control_level": "C1",
  "min_isolation_level": "I1",
  "max_coverage_gaps": 3,
  "allow_unsigned_baseline": false,
  "require_quiescent": true,
  "require_recovery_point": false,
  "require_protected_integrity_reference": false,
  "allow_self_authored_pass": true,
  "invariant_set": "domain_default",
  "freshness_window_seconds": null,
  "hash_algorithms": ["sha256"],
  "allow_metadata_shortcut": true,
  "time_source_outside_boundary_required": false
}
```

The second instance is permitted and useful. It is also weaker, and `author_relation: host_of_evaluated` combined with `allow_self_authored_pass: true` must be disclosed in the report as a limitation on the conclusion.

---

## 8. Out of Scope for `policy/0.1`

Policy negotiation, remote policy distribution, policy signing and key management, policy inheritance and composition, per-resource policies, and policy version migration. Each would expand the project beyond what version 0.1.0 needs to evaluate whether a workspace rollback can be verified.
