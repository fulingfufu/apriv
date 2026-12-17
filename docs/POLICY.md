# APRIV Policy Schema — `policy/0.1` and `policy/0.2`

**Version:** 0.1.0 (Draft); schema identifiers `apriv-policy/0.1` and `apriv-policy/0.2`
**Implementation status:** Custom policy loading is implemented (`verify --policy FILE`), for both `apriv-policy/0.1` and `apriv-policy/0.2`; `verify` uses the built-in `apriv-default` instance, version `0.1.0`, when no policy is given. `capture --policy-id` records provenance. `PASS` can be obtained through an explicit Policy such as `examples/policies/local-pass.json`; the substantiation required for a trusted `PASS` remains a choice made by the cited Policy. [Implementation progress](PROGRESS.md)
**Companion to:** `docs/SPEC.md` §6.10 and §10.1, `docs/MANIFEST.md` §11

> This document is normative and is published in English only. `SPEC.zh-CN.md` is a translation of the specification; this schema has no translation and English governs.

---

## 0. Why this document exists

The specification makes PASS conditional on a policy roughly fifteen times, and until this revision never defined what a policy is. That left every implementation to invent its own acceptance thresholds, so two conformant implementations could classify the same inputs differently.

A policy is the object that answers: which baseline trust dimensions are mandatory, which independence levels are acceptable, which observations must be treated as blockers, and whether an unsigned or self-authored baseline may ever support a PASS.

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
| `schema` | string | yes | Must be `apriv-policy/0.1` or `apriv-policy/0.2`. |
| `policy_id` | string | yes | Stable identifier. Cited by every report. |
| `version` | string | yes | Instance version. Two instances of different versions are different policies. |
| `author.identity` | string | yes | Who defined the policy. |
| `author.kind` | enum | yes | `specification`, `user`, `host`, `vendor`, `agent`, `adapter`. |
| `author_relation` | enum | yes | `outside_evaluated`, `host_of_evaluated`, `evaluated_party`, `unknown`. |
| `required_baseline_dimensions` | array of enum | yes | Subset of `provenance`, `capture_context`, `integrity`, `completeness`, `relevance`, `isolation`, `freshness`. Each must be established per `SPEC.md` §7.2, or the result cannot be PASS. |
| `min_control_level` | enum | yes | `C0`–`C3`. A `substantiated` C below this value prevents PASS; a declared level that was not substantiated satisfies no minimum. |
| `min_isolation_level` | enum | yes | `I0`–`I2`. Same effect as `min_control_level`. |
| `max_coverage_gaps` | integer | yes | MUST be the integer `0` in `apriv-policy/0.1` and `apriv-policy/0.2`. The field is retained so that the schema shape stays stable; it is **not** a tolerance and takes no part in any verdict. Any coverage gap blocks PASS regardless of this field (`MANIFEST.md` §10.3). A value other than `0` — positive, negative, `null`, or a non-integer — makes the policy invalid. |
| `allow_unsigned_baseline` | boolean | yes | If `false`, a baseline whose integrity reference is not protected cannot support PASS (§8 of `MANIFEST.md`). An unsigned baseline with a protected expected `root_hash` is not prohibited merely because it has no digital signature. |
| `require_quiescent` | boolean | yes | If `true`, both manifests must declare `QUIESCENT` and the verification must substantiate that declaration. |
| `require_recovery_point` | boolean | yes | If `true`, the baseline must declare a `recovery_point_id` accepted for this verification under this policy. Recovery-point acceptance is distinct from task association and from explicit baseline selection. Relevance is required when this field is true or when `relevance` appears in `required_baseline_dimensions`; the reason token is `baseline_dimension:relevance` in both cases. |
| `require_protected_integrity_reference` | boolean | yes | If `true`, the expected `root_hash` value must be held outside the evaluated party's write path. |
| `allow_self_authored_pass` | boolean | yes | If `false`, a policy whose `author_relation` is `evaluated_party` cannot yield PASS. |
| `invariant_set` | enum | yes | `domain_default`, `explicit`, or `both`. Governs which invariant set is applied (§10 of `MANIFEST.md`). |
| `freshness_window_seconds` | integer or `null` | yes | When set, the baseline capture time must fall within this window before verification. `null` means freshness is not required. |
| `hash_algorithms` | array of string | yes | Permitted manifest hash algorithms. Version 0.1.0 permits `["sha256"]` only; any other value makes the policy invalid. |
| `allow_metadata_shortcut` | boolean | yes | If `true`, an implementation may skip hashing unchanged files by size and mtime, but must declare it and measure its false-negative rate (`SPEC.md` §14.2). |
| `time_source_outside_boundary_required` | boolean | yes | If `true`, timestamps taken inside the evaluated trust boundary cannot support ordering-dependent conclusions. A conclusion that depends on ordering — freshness, quiescence, or any event ordering — then fails with its own token instead of being recorded as a harmless limitation. |
| `require_substantiated_independence` | boolean | yes in `apriv-policy/0.2` only (unknown field in 0.1) | If `true`, `PASS` requires both independence axes to be substantiated and to meet `min_control_level`/`min_isolation_level` (the 0.1 behavior). If `false`, the policy explicitly waives the substantiation requirement for both axes; both axes are still recorded (as `UNKNOWN` when unsubstantiated) and the report must disclose `relaxed: require_substantiated_independence true→false` in `policy.limitations`. |

---

## 3. Validation

A policy instance is valid only if all of the following hold:

- `schema` is exactly `apriv-policy/0.1` or `apriv-policy/0.2`.
- Under `apriv-policy/0.1`, the required fields are exactly the §2 fields other than `require_substantiated_independence`; supplying `require_substantiated_independence` in a 0.1 instance is an unknown field and makes the policy invalid.
- Under `apriv-policy/0.2`, the required fields are all §2 fields, including the boolean `require_substantiated_independence`; a missing field or a non-boolean value makes the policy invalid. All other validation rules are identical to 0.1.
- Every required field is present. A missing field is an invalid policy; it must not be defaulted in place.
- No field outside the required set for the declared schema version is present. Unknown fields make the policy invalid.
- Every enum value is one of the listed values. Case matters.
- `max_coverage_gaps` is the integer `0`. Any other value — positive, negative, `null`, or a non-integer — makes the policy invalid.
- `freshness_window_seconds` is a positive integer or `null`.
- `hash_algorithms` contains only values permitted for this schema version.

An invalid policy prevents any started verification from producing PASS, and also from producing a trusted DRIFT: without a valid instance the required baseline dimensions are undefined, so no comparison can be confirmed as a trusted one. Once the baseline start precondition in `SPEC.md` §9 is satisfied, the result is UNKNOWN with the reason `invalid_policy`. The token belongs to the T class of `MANIFEST.md` §10.3.2.

**Compatibility note.** Earlier drafts of this schema treated `max_coverage_gaps` as a configurable tolerance. Narrowing the accepted value to the integer `0` is a breaking change for any draft instance that sets another value: that instance is now invalid, not silently clamped to `0`. The schema identifier `apriv-policy/0.1` is unchanged because the field set is unchanged and no released instance exists; if a future need arises to accept both behaviours, a new identifier is the correct mechanism, not a redefinition of this one.

**Compatibility note for 0.2.** `apriv-policy/0.2` adds only the required boolean `require_substantiated_independence`; all other field validation and classification rules are those of `apriv-policy/0.1`. `require_substantiated_independence: true` behaves like 0.1. No reason token is added for waiving independence substantiation: when `false`, `control_level` and `isolation_level` do not apply, the two axes remain recorded, and the waiver is disclosed in `policy.limitations`.

---

## 4. Default Policy

`apriv-default/0.1` is the instance shown in §1. It is the default when a verification declares no policy, but a verification that declares no policy must still record that the default was used.

Its choices are deliberately strict, because the alternative — a permissive default — would let an implementation reach PASS without establishing anything:

- `min_control_level: C2` and `min_isolation_level: I1` mean a self-reported result or a shared privilege domain cannot reach PASS.
- `allow_unsigned_baseline: false` and `require_protected_integrity_reference: true` require the expected `root_hash` to be protected. This covers the state projection only; capture and provenance metadata outside that projection are a known limitation and MUST NOT be described as protected by `root_hash` alone (`MANIFEST.md` §4.2 and §8). A declared arrangement, or a value typed on a command line, does not satisfy the requirement (`MANIFEST.md` §8.1).
- `require_quiescent: true` requires a substantiated quiescence claim. A declaration alone, or per-object stability checks during capture, do not satisfy it (`MANIFEST.md` §10.4 item 8).
- Any coverage gap blocks PASS. After the trust gate permits a verdict, `MATCH` with gaps is `UNKNOWN` and `DIFFERENCES` with gaps is `DRIFT` with the gaps disclosed. A completed comparison with T-class reasons yields diagnostic `UNKNOWN` (`MANIFEST.md` §10.3 and §10.3.4). The `max_coverage_gaps` field is fixed at the integer `0` in this version: it preserves the schema shape and does not act as a tolerance.
- `allow_self_authored_pass: false` means a policy written by the evaluated party produces UNKNOWN for assurance purposes.

A stricter policy is permitted and is the normal way to raise assurance. A looser policy is permitted only if every relaxation is named in the report; a report that does not name it is non-conformant.

---

## 5. How PASS References Policy

Every PASS must cite the policy instance and the fields the conclusion depends on. No policy can waive the verification-start requirement for an explicitly selected, existing, saved, readable baseline, and no policy can create a baseline after capture has failed.

The following table is the binding mapping.

| Policy field | If not satisfied | Class | Result |
|---|---|---|---|
| policy instance valid | — | T | `UNKNOWN`, reason `invalid_policy` |
| `author_relation` = `evaluated_party` and `allow_self_authored_pass: false` | PASS prohibited | P | `UNKNOWN`, reason `policy_provenance` |
| `required_baseline_dimensions` any not established | PASS prohibited | T | `UNKNOWN`, reason `baseline_dimension:<name>` |
| `require_recovery_point: true` and no accepted `recovery_point_id`, or `relevance` required and not established | PASS prohibited | T | `UNKNOWN`, reason `baseline_dimension:relevance` |
| `freshness_window_seconds` set and the capture time cannot be placed inside the window, or the window comparison rests on an inside-boundary source while `time_source_outside_boundary_required: true` | PASS prohibited | T | `UNKNOWN`, reason `baseline_dimension:freshness` |
| `require_protected_integrity_reference: true` and reference not established as protected | PASS prohibited | T | `UNKNOWN`, reason `integrity_reference` |
| `allow_unsigned_baseline: false` and manifest unsigned without an established protected reference | PASS prohibited | T | `UNKNOWN`, reason `unsigned_baseline` |
| `invariant_set` requires a set this version cannot express (no explicit syntax) | PASS prohibited | T | `UNKNOWN`, reason `invariant_set_unsupported` |
| the set actually applied differs from `invariant_set` | PASS prohibited | T | `UNKNOWN`, reason `invariant_set` |
| C not substantiated, or `substantiated` below `min_control_level`; not applicable when `require_substantiated_independence` is `false` in 0.2 | PASS prohibited | P | `UNKNOWN`, reason `control_level` |
| I not substantiated, or `substantiated` below `min_isolation_level`; not applicable when `require_substantiated_independence` is `false` in 0.2 | PASS prohibited | P | `UNKNOWN`, reason `isolation_level` |
| `require_quiescent: true` and quiescence not substantiated, including because it rests on an inside-boundary source | PASS prohibited | P | `UNKNOWN`, reason `quiescence` |
| one or more coverage gap records exist | PASS prohibited | P | UNKNOWN with reason `coverage_gap` when no difference is confirmed; DRIFT with the gaps disclosed otherwise (`MANIFEST.md` §10.3) |
| `hash_algorithms` does not include the manifest's algorithm | comparison prohibited | V | `UNKNOWN`, reason `hash_algorithm` |
| `allow_metadata_shortcut: false` and a shortcut was used | PASS prohibited | P | `UNKNOWN`, reason `metadata_shortcut` |

The Class column follows `MANIFEST.md` §10.3.2 and decides what the reason blocks: V blocks the comparison, T blocks a trusted verdict, P blocks PASS only. A reason is recorded whenever its condition applies, independently of the others (`MANIFEST.md` §10.3.3). Apply the Result column through the decision order in `MANIFEST.md` §10.3.4. P reasons leave an otherwise supported DRIFT intact. This table defines no ordering of its own: token order is defined only in `MANIFEST.md` §11.2, and the row order here MUST NOT be read as precedence.

`invalid_policy` is T-class, not P-class: it blocks DRIFT as well as PASS, because the set of required dimensions is unknown while the instance is invalid.

`invariant_set` and `invariant_set_unsupported` are T-class and distinct. A schema-valid instance that this version cannot express MUST NOT also emit `invalid_policy` (`MANIFEST.md` §9.2): one condition contributes one token, and the comparison, if it runs, is diagnostic.

A coverage gap is never a threshold. The corresponding row states the outcome fixed by `MANIFEST.md` §10.3, not a configurable tolerance; no field in this schema can turn a gap into a PASS. `max_coverage_gaps` is fixed at `0` and takes no part in this mapping: no value of it changes any row above.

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
  "max_coverage_gaps": 0,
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

**Local PASS with waived independence substantiation** — `apriv-policy/0.2`, matching `examples/policies/local-pass.json`:

```json
{
  "schema": "apriv-policy/0.2",
  "policy_id": "local-pass",
  "version": "0.1.0",
  "author": {
    "identity": "APRIV local user",
    "kind": "user"
  },
  "author_relation": "host_of_evaluated",
  "required_baseline_dimensions": [],
  "min_control_level": "C0",
  "min_isolation_level": "I0",
  "max_coverage_gaps": 0,
  "allow_unsigned_baseline": true,
  "require_quiescent": false,
  "require_recovery_point": false,
  "require_protected_integrity_reference": false,
  "allow_self_authored_pass": false,
  "invariant_set": "domain_default",
  "freshness_window_seconds": null,
  "hash_algorithms": [
    "sha256"
  ],
  "allow_metadata_shortcut": false,
  "time_source_outside_boundary_required": true,
  "require_substantiated_independence": false
}
```

This instance is deliberately arranged so that a `MATCH` with no coverage gaps can be `PASS`: it requires no baseline trust dimensions, permits an unsigned baseline and an unprotected integrity reference, does not require quiescence or a recovery point, and sets `require_substantiated_independence: false` (with `min_control_level: C0` and `min_isolation_level: I0`). The report still records both independence axes as `UNKNOWN` and lists the waiver in `policy.limitations`; `PASS` is unavailable if any V-, T-, or P-class reason applies, including any coverage gap. It is a self-assessment policy, not third-party assurance.

---

## 8. Out of Scope for `policy/0.1`

Policy negotiation, remote policy distribution, policy signing and key management, policy inheritance and composition, per-resource policies, and policy version migration. Each would expand the project beyond what version 0.1.0 needs to evaluate whether a workspace rollback can be verified.
