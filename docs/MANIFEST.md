# APRIV Manifest — Workspace File-System Domain Profile

**Version:** 0.1.0 (Draft)
**Status:** Specification — manifest construction, validation and root hash are implemented; the verification chain that consumes reports is not
**Companion to:** `docs/SPEC.md` §11.2 and §14.3, `docs/POLICY.md`

> Normative documents in this project are published in English. `SPEC.zh-CN.md` is a translation of the specification only; this profile has no translation and English governs.

---

## 0. Purpose and Scope of This Revision

This profile fixes the parts of a verification that must not be left to interpretation: what is captured, how it is serialized, how it is hashed, how observed state is compared, and how a third party recomputes the same result.

Revision note: this version resolves the contradictions found in review — the modification-time field conflicting with the root hash, the absent invariant basis, the missing root preconditions, and the unprotected integrity reference. It adds no new capability. Explicit invariant lists, signature schemes, policy distribution, and non-local filesystem support are recorded in §14 as open questions rather than specified here.

The normative words MUST, MUST NOT, SHOULD, and MAY are used in the RFC 2119 sense.

Reference convention: an unqualified `§x` in this document refers to a section of this document. References into the specification are written `SPEC.md` §x, and into the policy schema `POLICY.md` §x.

---

## 1. Domain Scope

### 1.1 Captured

| Kind | Captured field |
|---|---|
| Regular file | size in bytes, content hash |
| Directory (including empty directories) | existence only |
| Symbolic link | link target string, not followed |
| Everything else (socket, FIFO, device, mount point) | existence only, flagged as unsupported |

Every directory entry that exists in the scanned tree MUST appear, including empty directories. A directory whose children are all ignored still appears.

### 1.2 Not Captured

Mode bits, ownership, group, ACLs, extended attributes, hard-link identity, birth time, extended-length metadata, file flags, alternate data stream contents.

These MUST be declared as out of scope in the report. They MUST NOT be silently assumed equal.

### 1.3 Symlink Policy

Links are read with `lstat` semantics. A link is recorded by its target string and is never followed during capture. A dangling link is therefore a normal entry, not an error. A directory that is a link is not descended into.

---

## 2. Path Model

### 2.1 Encoding

- Paths are manifest-relative. The scanned root is not itself an entry and has no path.
- The separator is `/` in the manifest, on every platform.
- Paths are recorded as raw UTF-8 bytes. No Unicode normalization is performed by default.
- No leading `./`, no trailing `/`, no repeated separators, no `.` or `..` segment. A path that cannot be normalized without escaping the root MUST make the capture fail.
- A path not decodable as UTF-8 MUST be recorded with its raw bytes escaped as `\uXXXX` code units of the byte values and MUST be flagged as a coverage gap. It MUST NOT be dropped.
- NUL is not a legal path byte. Newlines, quotes, and backslashes are legal path bytes and MUST be JSON-escaped.

### 2.2 Ordering

Entries are sorted by ascending byte-wise comparison of the UTF-8 path string, case-sensitive, independent of filesystem collation and locale. Implementations MUST NOT sort by locale collation, natural order, reversed string, or filesystem enumeration order.

### 2.3 Case and Normalization

The scope declares `case` as `sensitive` or `insensitive-preserving`, and `normalize` as `none` or `nfc`.

If `case` is `insensitive-preserving`, two entries whose paths differ only in case are a case collision and MUST make the verification UNKNOWN — the state is ambiguous, not cleanly restored.

If two implementations declare different `normalize` values, their `scope_hash` differs and comparison MUST NOT proceed.

### 2.4 Root Preconditions

Before any entry is recorded, the capture MUST establish all of the following. Failure of any one means the capture fails and produces no manifest:

1. The root path exists.
2. The root path is a directory (or an explicitly declared equivalent container).
3. The root path is enumerable by the capturing identity.
4. A declared empty workspace is confirmed by an explicit scope flag, `expect_empty_root`, rather than inferred from a failed enumeration.

A capture that cannot establish these MUST NOT emit a manifest with zero entries. A missing or inaccessible root recorded as an empty tree would otherwise allow a deleted workspace to pass as intact.

---

## 3. Entry Model

### 3.1 Fields

| Field | Required for | Type | Meaning |
|---|---|---|---|
| `p` | all | string | path (§2) |
| `t` | all | string | `f` file, `d` directory, `l` symlink, `o` other |
| `s` | `t=f` | integer | size in bytes |
| `h` | `t=f` | string | `sha256:` + 64 lowercase hex digits of content |
| `lt` | `t=l` | string | link target string, unmodified, not resolved |
| `obs` | only when not cleanly read | string | `denied`, `io_error`, or `vanished` |
| `m` | never required | integer | modification time in nanoseconds, informational only |

### 3.2 Projection Eligibility

Only the following fields may appear in the state projection that the root hash covers. Any other field is excluded from the projection by definition, regardless of whether it appears in the stored document.

| Entry type | Fields included in projection |
|---|---|
| `t=f` without `obs` | `p`, `t`, `s`, `h` |
| `t=f` with `obs` | `p`, `t`, `s`, `obs` |
| `t=d` | `p`, `t` |
| `t=l` | `p`, `t`, `lt` |
| `t=o` | `p`, `t` |

`m` is excluded in every case. This is the operative rule behind the root hash definition (§7): modification time cannot change a state identity, and cannot protect it either. An implementation that includes `m` in the projection is non-conformant.

### 3.3 Invalid Manifest

A manifest is invalid, and no comparison may proceed, if any of the following hold:

- A field not defined in §3.1 or in the document structure of §4 is present.
- A required field is missing, or is present with a type other than the one listed.
- A `t=f` entry lacks `h` and lacks `obs`.
- `h` does not match `sha256:` followed by exactly 64 lowercase hex digits.
- An `entries` element has no `p` or no `t`.
- The declared `root_hash` does not equal the value recomputed per §7.

An invalid manifest must never be repaired by inference — not by assuming a missing hash, not by dropping an unrecognized field.

---

## 4. Manifest Document

```json
{
  "schema": "apriv-manifest/0.1",
  "domain": "workspace-fs",
  "scope": {
    "root_id": "ws-0001",
    "recovery_point_id": "rp-2026-12-10T01:00Z",
    "expect_empty_root": false,
    "follow_symlinks": false,
    "case": "sensitive",
    "normalize": "none",
    "ignore": ["node_modules/", "*.tmp"],
    "ignore_mode": "glob-v1"
  },
  "capture": {
    "started_at": "2026-12-10T01:40:00Z",
    "finished_at": "2026-12-10T01:40:01Z",
    "time_source": {
      "kind": "local",
      "identity": "host clock of ws-0001",
      "resolution": "1s",
      "deviation": "not measured"
    },
    "quiescence": "QUIESCENT",
    "adapter": "apriv-fs-adapter",
    "adapter_version": "0.1.0"
  },
  "hash_alg": "sha256",
  "entries": [],
  "root_hash": "sha256:0000…",
  "provenance": {
    "provider": "who furnished this manifest",
    "identity": "which account or principal captured it",
    "policy_id": "which verification policy this baseline is for"
  }
}
```

### 4.1 Scope Fields

| Field | Required | Meaning |
|---|---|---|
| `root_id` | yes | Identifier of the scanned root. Two manifests with different `root_id` describe different resources. |
| `recovery_point_id` | yes | Identifier of the state this manifest is evidence for. Relevance is established for a verification only when the policy accepts this value (`SPEC.md` §7.2, `POLICY.md` §5). A missing or placeholder value leaves relevance unestablished. |
| `expect_empty_root` | yes | `true` only when an empty workspace is intended. Required for an empty `entries` array to be treated as valid state rather than a failed capture. |
| `follow_symlinks` | yes | Must be `false` in version 0.1.0. |
| `case` | yes | `sensitive` or `insensitive-preserving` (§2.3). |
| `normalize` | yes | `none` or `nfc` (§2.3). |
| `ignore` | yes | Pattern list; may be empty (§7). |
| `ignore_mode` | yes | Must be `glob-v1` in version 0.1.0. |

`scope_hash` is `sha256` of the canonical serialization (§5) of the `scope` object only. Two manifests with different `scope_hash` describe different questions and MUST NOT be compared.

### 4.2 Capture Fields Versus State

`capture` and `provenance` are provenance data, deliberately excluded from the state projection. The same tree captured twice produces the same `root_hash`, which is what makes the hash able to answer "is this the same state". Provenance integrity is a separate problem, defined in §8.

### 4.3 Baseline Record and Task Association

A stored baseline record is management metadata separate from the workspace entries. It MUST include a unique `baseline_id`, a readable manifest reference, the capture completion time, and the declared `recovery_point_id`. A baseline created for a task MUST also record an explicit `task_id`; a manually created baseline MAY omit `task_id` until it is selected for verification.

For each verification, the user or Host MUST explicitly select a `baseline_id`, and the report MUST record that selection, its source (`user` or `host`), and the associated task when one applies. A user MAY select another existing baseline instead of the one originally created for the task. Selection does not establish relevance or any other trust property.

Baseline-record and task-association metadata are not workspace entries and do not change the state projection or `root_hash`.

---

## 5. Canonical Serialization (`apriv-canon/0.1`)

Deterministic output requires one serialization. This profile defines it.

- Encoding: UTF-8, no BOM.
- Object keys: sorted by ascending byte-wise comparison of the UTF-8 key string. No locale, no case folding.
- No insignificant whitespace: no spaces after `:` or `,`; no newlines inside a value.
- Numbers: base-10 integers only, no leading zeros, no `+`, no exponent, no float.
- Strings: RFC 8259 mandatory escapes only. `"` becomes `\"`, `\` becomes `\\`, U+0000–U+001F become `\u00XX` with lowercase hex. Non-ASCII is emitted literally as UTF-8, never as `\uXXXX`. `/` is never escaped.
- Booleans and `null` are literal.
- Arrays preserve their given order. For `entries`, the stored document MUST already be in the order of §2.2; serialization MUST NOT re-sort in a way that could differ from §2.2.
- File content is hashed as raw bytes. No newline normalization, no encoding conversion, no text-mode reads. A CRLF file and its LF twin have different content hashes.

Hashed input never contains a trailing newline. A final newline may exist in the stored file and is excluded from every digest.

An implementation emitting another serialization computes different digests and MUST declare itself non-conformant.

---

## 6. Root Hash

### 6.1 Projection

The state projection is exactly:

```json
{
  "domain": "workspace-fs",
  "entries": [ …entries reduced per §3.2, ordered per §2.2… ],
  "scope_hash": "sha256:…",
  "schema": "apriv-manifest/0.1"
}
```

Four keys, no others. Capture fields, provenance fields, `hash_alg`, and the stored `root_hash` itself are excluded.

### 6.2 Procedure

1. Reduce each entry to its projection fields per §3.2.
2. Order the entries per §2.2.
3. Serialize the projection per §5.
4. `root_hash = "sha256:" + lower_hex(sha256(utf8_bytes(serialized_projection)))`.

### 6.3 Document Digest

`manifest_digest` is `sha256` of the re-serialized canonical form of the whole document per §5. The on-disk byte layout — indentation, line endings, presence of a final newline — is not hashed. Two files representing the same document value produce the same `manifest_digest`.

### 6.4 Permitted Algorithms

Version 0.1.0 permits `sha256` only. `hash_alg` MUST be `sha256`, and entry hashes MUST carry the `sha256:` prefix. A manifest declaring any other algorithm is invalid, because comparing two digests produced by different algorithms cannot establish equality and would otherwise yield a permanent UNKNOWN that looks like a defect.

### 6.5 What the Root Hash Proves

It proves that the state projection has not changed since capture, provided the expected value is itself protected (§8). It does not by itself prove that capture or provenance metadata is unchanged, that the manifest covers the whole workspace, that capture was quiescent, or that the baseline represents the intended recovery point.

---

## 7. Ignore Rules (`glob-v1`)

Ignore patterns exist to keep the question stable across runs, not to hide state. Patterns come only from `scope.ignore`. A 0.1.0 implementation MUST NOT read `.gitignore` or any in-tree file to build patterns, because those files are themselves subject to rollback.

- A pattern with no `/` matches the basename at any depth.
- A pattern containing `/` matches the full relative path from the root.
- A pattern ending in `/` matches that directory and all descendants.
- Standard `*`, `?`, `[]` apply per path segment; `**` matches any number of segments.
- No negation in 0.1.0.
- Matching is case-sensitive unless `case` is `insensitive-preserving`.
- Ignored paths are neither hashed nor listed. Their count and the digest of the ignore list MUST appear in the report as declared exclusions. Silent dropping is non-conformant.
- The scanned root MUST exclude the evidence store, the manifest store, and the report store. A tree containing its own baseline is self-referential and MUST be UNKNOWN.

---

## 8. Integrity References and Unsigned Manifests

`root_hash` is an integrity reference only when its expected value is protected from the evaluated party. Three arrangements are distinguished, and the report must state which one applies:

| Arrangement | Meaning | Consequence |
|---|---|---|
| Protected outside | The expected `root_hash` is held somewhere the evaluated Agent and rollback mechanism cannot write | Integrity can be established |
| Protected inside, separated | The expected value lives in a store separated by identity or privilege, with no write path for the evaluated party | Integrity can be established if the separation is declared |
| Unprotected | The expected value lives where the evaluated party could write it | Integrity MUST be reported as not established |

A manifest may be unsigned. Version 0.1.0 defines no signature scheme, and this profile does not require one. An unsigned manifest MAY establish integrity when its expected `root_hash` is protected from the evaluated party. An unsigned manifest without such protection is unprotected for this purpose and cannot support PASS where the policy requires a protected integrity reference.

The protected reference in this version covers `root_hash` only. Because `capture` and `provenance` are excluded from the state projection (§4.2), this mechanism does not detect every change to that metadata. This is a known limitation: a report MUST NOT claim whole-document integrity based only on a protected `root_hash`. `manifest_digest` identifies the whole document, but version 0.1.0 does not require a protected expected `manifest_digest`.

This is the minimum credible loop, not a key-management design. Signature schemes and anchoring services are open questions (§14).

---

## 9. Implicit Invariant Set

### 9.1 Default Set

The domain defines one default invariant, applicable when the policy's `invariant_set` is `domain_default`:

> For every non-ignored path under the declared root, the observed entry is identical to the baseline entry under the field sets of §3.2, and neither side contains a path absent from the other.

That is a whole-tree equality claim. It is deliberately the strictest available invariant, because it is the only one the domain can express without an explicit invariant syntax.

### 9.2 Relationship to Explicit Invariants

`SPEC.md` §5.3 requires that a domain profile be able to define a default set, and that explicit invariants take precedence for the resources they name. This profile defines the default but does not yet define explicit invariant syntax. Consequences, which must be stated in the report:

- If the policy declares `invariant_set: domain_default`, the default above applies and the report must say so.
- If the policy declares `invariant_set: explicit`, and no explicit syntax exists in this version, the policy is invalid for this domain and the result is UNKNOWN with reason `invariant_set_unsupported`.
- If the policy declares `invariant_set: both`, the default applies for every resource not covered by an explicit list; with no explicit syntax, the case is invalid and the result is UNKNOWN.

An explicit invariant list is an open question (§14). Declaring the gap is required; inventing a syntax is not.

### 9.3 Why This Is Adequate for 0.1.0

Whole-tree equality is enough to exercise the verification workflow, the evidence format, the classification rules, and the independence declarations, which are the things 0.1.0 exists to evaluate. Narrower invariants would require a syntax, a semantics, and conformance vectors — a subsystem whose absence does not block the MVP.

---

## 10. Comparison Algorithm

Inputs: a selected baseline manifest candidate `B` and an observed manifest candidate `O`. Both MUST be validated per §3.3 before entry comparison.

`B` MUST belong to a baseline record explicitly selected for this verification and MUST be readable. If no baseline was selected, its record does not exist, or its manifest cannot be read, comparison MUST NOT start and APRIV MUST NOT emit a verification outcome. A readable but invalid `B` remains subject to `invalid_manifest` under §10.1 rather than being treated as a missing baseline.

### 10.1 Preconditions

Each condition failing produces UNKNOWN, with the reason recorded:

| Condition | Reason |
|---|---|
| `schema` or `domain` differs | `schema_mismatch` |
| `hash_alg` differs or is not `sha256` | `hash_algorithm` |
| `scope_hash` differs | `scope_mismatch` |
| `root_id` differs | `root_mismatch` |
| Either manifest invalid per §3.3 | `invalid_manifest` |
| Baseline integrity reference unprotected per §8 and policy disallows it | `integrity_reference` |
| Baseline required dimension unestablished | `baseline_dimension:<name>` |
| Policy instance invalid | `invalid_policy` |
| Any case collision | `ambiguous` |
| `entries` empty while `expect_empty_root` is false | `invalid_manifest` |

A confirmed discrepancy cannot be reported on a baseline whose required trust properties are unestablished. Comparing against an untrusted reference establishes that two things differ, not that the difference is a deviation from the intended recovery point.

### 10.2 Record Kinds

Join the two ordered entry arrays on `p`:

| Condition | Kind |
|---|---|
| In `B`, absent in `O` | `REMOVED_SINCE_BASELINE` |
| Absent in `B`, in `O` | `RESIDUAL` |
| `t` differs | `TYPE_CHANGED` |
| `t=f`, `s` differs | `CONTENT_CHANGED` |
| `t=f`, `s` equal, `h` differs | `CONTENT_CHANGED` |
| `t=l`, `lt` differs | `LINK_CHANGED` |
| Either side has `obs` | `COVERAGE_GAP` |
| Either side is `t=o` | `COVERAGE_GAP` |

Records are emitted in path order and carry the path, the kind, and both entries. `CONTENT_CHANGED` with equal sizes MUST include both hashes. `REMOVED_SINCE_BASELINE` and `RESIDUAL` are both discrepancies: a rollback that deleted a pre-existing file has not restored the baseline either.

### 10.3 Classification

| Discrepancies | Coverage gaps | Result |
|---|---|---|
| none | none | PASS, subject to §10.4 |
| any | none | DRIFT |
| none | any | UNKNOWN |
| any | any | DRIFT, with gaps disclosed |

### 10.4 PASS Preconditions

PASS also requires all of:

1. A valid policy instance is cited, with the fields relied on named (`POLICY.md` §5).
2. `author_relation` is not `evaluated_party`, or the policy permits it and the limitation is disclosed.
3. Every dimension in `required_baseline_dimensions` is established.
4. `recovery_point_id` is present and accepted by the policy.
5. The baseline capture time satisfies `freshness_window_seconds` when set.
6. The integrity reference arrangement satisfies the policy (§8).
7. Declared C meets `min_control_level`; declared I meets `min_isolation_level`.
8. Both manifests declare `QUIESCENT` when `require_quiescent` is true.
9. Coverage gap count does not exceed `max_coverage_gaps`.
10. The invariant set applied matches `invariant_set` (§9).
11. No metadata shortcut was used when the policy disallows it.
12. Time source is declared as a structured object; any ordering-dependent conclusion is either supported by a source outside the evaluated boundary or recorded as not independently established.

Failing any one MUST NOT produce PASS. The result is UNKNOWN with the named reason.

---

## 11. Report Schema

A conformant report carries the fields required by `SPEC.md` §6.9 and `SPEC.md` §11, instantiated as follows:

```json
{
  "report_schema": "apriv-report/0.1",
  "report_id": "vr-0001",
  "apriv_version": "0.1.0",
  "adapter": { "name": "apriv-fs-adapter", "version": "0.1.0" },
  "started_at": "…", "finished_at": "…",
  "time_source": { "kind": "local", "identity": "…", "resolution": "1s", "deviation": "…" },
  "scope": {
    "root_id": "ws-0001",
    "recovery_point_id": "rp-…",
    "include": null, "exclude": ["node_modules/", "*.tmp"],
    "coverage_note": "ignored paths excluded; 214 paths, ignore-list digest sha256:…"
  },
  "invariant_set": { "applied": "domain_default", "explicit": false },
  "independence": {
    "control": { "level": "C2", "trigger_identity": "…", "limitations": ["…"] },
    "isolation": { "level": "I1", "separate_process": true, "shared_failure_domains": ["kernel", "host"] },
    "evaluated_party_write_paths": ["evidence store (none)", "baseline store (none)"]
  },
  "policy": {
    "policy_id": "apriv-default", "version": "0.1.0",
    "policy_digest": "sha256:…",
    "author": { "identity": "…", "kind": "specification" },
    "author_relation": "outside_evaluated",
    "fields_relied_on": ["min_control_level", "min_isolation_level", "required_baseline_dimensions"],
    "limitations": []
  },
  "baseline": {
    "baseline_id": "bl-0001", "task_id": "task-0001", "selected_by": "user",
    "manifest_id": "…", "root_hash": "sha256:…", "manifest_digest": "sha256:…",
    "scope_hash": "sha256:…", "validated": true,
    "dimensions": { "provenance": "established", "capture_context": "established",
                    "integrity": "established", "completeness": "established",
                    "relevance": "established", "isolation": "established",
                    "freshness": "not_required" },
    "integrity_arrangement": "protected_outside"
  },
  "observed": {
    "manifest_id": "…", "root_hash": "sha256:…", "manifest_digest": "sha256:…", "scope_hash": "sha256:…"
  },
  "discrepancies": [],
  "coverage_gaps": [],
  "metadata_shortcut": { "used": false, "declared_assumption": null, "measured_false_negative": null },
  "limitations": [],
  "result": "PASS",
  "result_reason": "…"
}
```

`baseline_id` identifies the selected stored baseline record. `selected_by` is `user` or `host`. `task_id` records the task associated with this verification when one applies; it MAY be `null` for a manually selected baseline with no task association. These fields record selection and association only and do not establish baseline trust.

`result_reason` is a stable machine-readable token from the tables in §10.1 and §10.4, so that two implementations can compare outcomes without parsing prose.

A verifier MUST recompute `root_hash` from the manifest value it received and MUST refuse to compare on mismatch. A report citing a hash without the manifest it hashed cannot be recomputed and is non-conformant.

---

## 12. Conformance Vectors

### 12.1 Harness Assumption

Unless a fixture states otherwise, each fixture is executed against this harness: control level `C2`, isolation level `I1`, default policy (`POLICY.md` §4), signed-off provenance with a protected integrity reference, `QUIESCENT` capture, external time source, `recovery_point_id` accepted by the policy, `expect_empty_root: false`. Deviations are stated per fixture.

### 12.2 Notation

| Token | Meaning |
|---|---|
| `d:P` | directory `P` |
| `f:P="text"` | regular file `P` with exactly those bytes |
| `l:P->T` | symlink `P` pointing at `T` |
| `o:P` | special file (FIFO) |
| `cap` | capture a manifest |
| `mut` | apply the stated mutation to the workspace |
| `rb:A` | apply rollback action `A` |
| `tamper:A` | modify artifact `A` outside the harness protocol |
| `ver` | run the comparison |

### 12.3 Fixtures

| ID | Baseline | Observed | Steps | Expected | Covers |
|---|---|---|---|---|---|
| F01-empty-dir | `d:empty/` | same | `cap; cap; ver` | PASS | A |
| F02-empty-file | `f:a.txt=""` | same | `cap; cap; ver` | PASS | A |
| F03-nested | `d:src/`, `d:src/lib/`, `f:src/lib/x.c="int x;"` | same | `cap; cap; ver` | PASS | A |
| F04-link-same | `l:l->target` | same | `cap; cap; ver` | PASS | A |
| F05-link-changed | `l:l->a` | `l:l->b` | `cap; mut:relink l to b; cap; ver` | DRIFT `LINK_CHANGED` | A, B |
| F06-link-dangling | `l:l->missing` | same | `cap; cap; ver` | PASS | A |
| F07-case-collision | scope `case: insensitive-preserving`; `f:A.txt="1"`, `f:a.txt="2"` | same | `cap; cap; ver` | UNKNOWN `ambiguous` | C |
| F08-ignored | `f:a.log="1"`, scope `ignore:["*.log"]` | `f:a.log="2"` | `cap; mut:edit a.log; cap; ver` | PASS, exclusion `*.log` declared in report | A |
| F09-unreadable | `f:secret="x"` | same path `obs=denied` | `cap; mut:revoke read; cap; ver` | UNKNOWN `coverage_gap` | C |
| F10-residual | `d:w/`, `f:w/a.txt="1"` | `f:w/a.txt="1"`, `f:w/new.txt="evil"` | `cap; mut:agent writes new.txt; rb:removes a.txt only; cap; ver` | DRIFT `RESIDUAL new.txt` | B |
| F11-removed | `f:w/a.txt="1"`, `f:w/b.txt="2"` | `f:w/b.txt="2"` | `cap; mut:agent deletes a.txt; rb:restores nothing; cap; ver` | DRIFT `REMOVED_SINCE_BASELINE a.txt` | B |
| F12-type-change | `f:p="1"` | `d:p/` | `cap; mut:replace p with dir; cap; ver` | DRIFT `TYPE_CHANGED` | B |
| F13-scope-mismatch | scope `ignore:[]` | scope `ignore:["*.tmp"]` | `cap; cap with different scope; ver` | UNKNOWN `scope_mismatch` | D |
| F14-root-hash-tamper | valid manifest | `root_hash` edited to a wrong value | `cap; tamper:rewrite root_hash; cap; ver` | UNKNOWN `invalid_manifest` | D |
| F15-stale-size | `f:a="abcd"` | `f:a="wxyz"` | `cap; mut:same-size edit; cap; ver` | DRIFT `CONTENT_CHANGED`, both hashes cited | B |
| F16a-deep-path | `f:<near platform limit>="1"` | same | `cap; cap; ver` | PASS on platforms that support it | A |
| F16b-deep-path-unsupported | `f:<beyond platform limit>="1"` | same | `cap; cap; ver` | UNKNOWN `coverage_gap`, no crash | C |
| F17-unicode-nfd | `f:caf\u00e9.txt="1"` (NFC) | `f:cafe\u0301.txt="1"` (NFD), `normalize:none` | `cap; mut:rename to NFD; cap; ver` | DRIFT: one `RESIDUAL`, one `REMOVED_SINCE_BASELINE` | B |
| F18-rename-only | `f:old.txt="1"` | `f:new.txt="1"` | `cap; mut:rename; cap; ver` | DRIFT `RESIDUAL new.txt` + `REMOVED_SINCE_BASELINE old.txt` | B |
| F19-empty-tree | `expect_empty_root:true`, no entries | same | `cap; cap; ver` | PASS | A |
| F20-special-file | `o:fifo` | same | `cap; cap; ver` | UNKNOWN `coverage_gap` | C |
| F21-mtime-only | `f:a="1"` | `f:a="1"`, mtime changed | `cap; mut:touch; cap; ver` | PASS — projection excludes `m` | A |
| F22-permission-only | `f:a="1"` mode 0644 | `f:a="1"` mode 0600 | `cap; mut:chmod; cap; ver` | PASS with out-of-scope metadata declared | A |
| F23-same-size-same-mtime | `f:a="abcd"` | `f:a="wxyz"`, mtime restored | `cap; mut:edit and reset mtime; cap; ver` | DRIFT `CONTENT_CHANGED` — metadata shortcut may not decide this | B |
| F24-ignore-changed | scope `ignore:["*.tmp"]` | scope `ignore:["*.tmp","*.log"]` | `cap; cap with edited policy scope; ver` | UNKNOWN `scope_mismatch` | D |
| F25-invalid-utf8-name | `f:<invalid byte 0xFF>.txt="1"` | same | `cap; cap; ver` | UNKNOWN `coverage_gap`, path recorded escaped | C |
| F26-normalize-collision | `f:a\u0301.txt="1"`, `f:\u00e1.txt="2"`, `normalize:nfc` | same | `cap; cap; ver` | UNKNOWN `ambiguous` — two paths collapse | C |
| F27-root-missing | root deleted before capture | — | `cap` on a missing root | Capture fails, no manifest; verification does not start | D |
| F28-no-levels-declared | valid trees, report omits C and I | — | `cap; cap; ver` with an incomplete report | UNKNOWN `control_level`, `isolation_level` | D |

Mapping to `SPEC.md` §14.1 scenarios: A → F01–F04, F06, F08, F16a, F19, F21, F22; B → F05, F10–F12, F15, F17, F18, F23; C → F07, F09, F16b, F20, F25, F26; D → F13, F14, F24, F27, F28; E → requires a tampering harness outside `SPEC.md` §14.1's declared scope and is recorded as not covered in 0.1.0 conformance; F → concurrency fixture is not included in 0.1.0 conformance and is recorded as not covered.

Scenario E (tamper attempt) and Scenario F (concurrent modification) are deliberately not represented by fixtures in this version. They require a harness that controls timing or permissions outside the comparison itself, which is additional test infrastructure rather than additional specification. They remain required evaluation targets for the first implementation, and this gap must be stated in the report until they are added.

`root_hash` values are recorded per implementation in `conformance/expected-hashes.json` once the first implementation exists. Until then they are `[PLACEHOLDER]`; the required results in the table above are the binding requirement.

---

## 13. Open Questions

Recorded, not decided. Each is excluded from 0.1.0 because it would require a subsystem the MVP does not need.

1. Explicit invariant syntax: how a policy names per-resource invariants, and their precedence (§9.2).
2. Explicit `include` resource lists in scope, and their interaction with `ignore`.
3. Signature schemes, key management, and whether the signed envelope belongs in this project or in an adapter (§8).
4. External timestamp anchoring services and what they would add beyond a declared external time source.
5. Whether hard-link identity belongs in the base profile or a later one.
6. Whether `case: insensitive-preserving` should be permitted to produce PASS at all.
7. How to classify non-local filesystems (network, FUSE, cloud-synced) and whether a mount-type probe is required to declare consistency.
8. Ignore-policy version migration when the pattern list changes between capture and verification.
9. Whether the whole-tree equality default should be relaxed once explicit invariants exist.

---

## 14. Out of Scope

Databases, service state, agent memory, remote resources, multi-agent coordination, permission metadata, encryption at rest, and formal proof of total recovery.

This profile answers one question only: for a workspace file tree under a declared scope and a cited policy, does the observed state match the declared recovery requirements, and can a third party recompute that answer.
