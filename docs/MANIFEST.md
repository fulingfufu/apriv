# APRIV Manifest — Workspace File-System Domain Profile

**Version:** 0.1.0 (Draft)
**Implementation status:** The Windows/NTFS CLI captures baselines and uses the stored scope for verification. It reports `UNKNOWN / NOT_PERFORMED` when a V reason blocks the join, and diagnostic `UNKNOWN` after a completed join. Trusted verdicts and full conformance remain implementation and evaluation targets. [Implementation progress](PROGRESS.md)
**Companion to:** `docs/SPEC.md` §11.2 and §14.3, `docs/POLICY.md`

> Normative documents in this project are published in English. `SPEC.zh-CN.md` is a translation of the specification only; this profile has no translation and English governs.

---

## 0. Purpose and Scope of This Revision

This profile fixes the parts of a verification that must not be left to interpretation: what is captured, how it is serialized, how it is hashed, how observed state is compared, and how a third party recomputes the same result.

Revision note: this version resolves the contradictions found in review — the modification-time field conflicting with the root hash, the absent invariant basis, the missing root preconditions, and the unprotected integrity reference. It adds no new capability. Explicit invariant lists, signature schemes, and non-local filesystem support are recorded as open questions in [§13](#13-open-questions). Policy distribution is addressed in [POLICY.md §8](POLICY.md#8-out-of-scope-for-policy01).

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

A `t=l` entry MUST carry a target string in `lt` (§3.1 and §3.3). When a reparse point cannot be opened to read its target and the capture can retain the entry, capture records `t=o` with `obs`. The join treats that observation as a coverage gap (§10.2). In the Windows adapter, failures reading or validating the target after opening the handle fail capture.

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

Entries are sorted by ascending byte-wise comparison of the UTF-8 path string, case-sensitive, independent of filesystem collation and locale. Implementations MUST NOT sort by locale collation, natural order, reversed string, or filesystem enumeration order. The order is **strictly ascending**: an entry whose `p` equals a previous entry's `p` is a duplicate, not a tie, and a manifest that contains the same `p` twice is invalid (§3.3). A comparison MUST NOT pair one baseline entry with several observed entries.

### 2.3 Case and Normalization

The scope declares `case` as `sensitive` or `insensitive-preserving`, and `normalize` as `none` or `nfc`.

If `case` is `insensitive-preserving`, two entries whose paths differ only in case are a case collision and MUST make the verification UNKNOWN — the state is ambiguous, not cleanly restored.

Collision handling is defined at two separate layers, and an implementation MUST NOT conflate them:

- **Capture layer.** A capture MAY refuse a tree that contains a collision under the declared `case` or `normalize`. When it refuses, it MUST fail closed, produce no manifest, and report an *operational capture failure*. A capture failure is not a verification result: no verification report may be emitted in its place, and no result token may be used to describe it. A capture MUST NOT drop or merge one of the colliding paths in order to obtain a manifest.
- **Comparison layer.** If either input manifest contains a collision under its own declared `case` or `normalize`, the comparison MUST report `ambiguous` and the verification result is UNKNOWN. This rule applies to the baseline manifest and to the observed manifest independently, whether this implementation produced them or they were supplied as a conformance vector.

A normalized-path collision (`normalize: nfc`) is handled exactly like a case collision at both layers. For the comparison precheck, use the supported fold modes that the candidate actually declares, applying NFC before case folding when both are declared. A missing or invalid mode contributes no transform. A collision between two distinct valid paths can be established with those local declarations even when other fields fail validation (§10.3.3).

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
| `s` | `t=f` | integer | size in bytes, as reported by the directory enumeration that produced this entry. When the content is read, the size reported by the opened handle MUST agree with it; the enumeration value is retained when the content cannot be read |
| `h` | `t=f` | string | `sha256:` + 64 lowercase hex digits of content |
| `lt` | `t=l` | string | link target string, unmodified, not resolved |
| `obs` | only when not cleanly read | string | `denied`, `io_error`, or `vanished` records an incomplete observation of the entry. The enumerated path and any observed regular-file type and size are retained. An unreadable reparse point retained by capture uses `t=o` (§1.3) |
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

`m` is excluded in every case. This is the operative rule behind the root hash definition (§6.1–§6.2): modification time cannot change a state identity, and cannot protect it either. An implementation that includes `m` in the projection is non-conformant.

### 3.3 Invalid Manifest

A manifest is invalid, and no comparison may proceed, if any of the following hold:

- A field not defined in §3.1 or in the document structure of §4 is present.
- A required field is missing, or is present with a type other than the one listed.
- A `t=f` entry lacks `h` and lacks `obs`.
- `h` does not match `sha256:` followed by exactly 64 lowercase hex digits.
- An `entries` element has no `p` or no `t`.
- Two entries carry the same `p`. Duplicate paths are a structural defect, not a collision under `case` or `normalize`, and they are rejected before hashing and before the join; they are never resolved by keeping the first, the last, or by pairing entries.
- The declared `root_hash` does not equal the value recomputed per §6.1–§6.2.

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

By default a verification reuses the baseline `scope` verbatim when it captures the observed state, so the two manifests share `scope_hash` by construction. An implementation MAY accept an explicit scope override for the observed manifest. When it does, it MUST record the override in the report, MUST NOT apply it silently, and MUST report `scope_mismatch` when the resulting `scope_hash` differs from the baseline's. Version 0.1.0 does not require the override interface; a conformance vector that supplies two manifests with different scopes tests the comparison rule, not a supported command-line path.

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

### 6.6 Record Digest

`record_digest` is `sha256` of the re-serialized canonical form (§5) of the stored baseline record document defined in §4.3, with no field excluded and no field added. The on-disk byte layout is not hashed, for the same reason as §6.3.

`record_digest` is a digest computation only. It identifies the record document; it does not protect it. A digest whose expected value is not held outside the evaluated party's write path provides no integrity property, and §8 applies unchanged: an unprotected expected value cannot establish integrity. Computing `record_digest` does not close the trust-root problem and MUST NOT be described as doing so.

`record_digest` is not a field of the record document and MUST NOT appear in it. It is computed over the stored record and recorded outside that document — in the verification report or in an external reference. A record that contains a digest of itself, or a digest computed over a document that contains it, is self-referential and invalid.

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
- The scanned root MUST exclude the evidence store, the manifest store, and the report store. A tree containing its own baseline is self-referential and MUST be refused at capture: the capture fails closed, produces no manifest, and reports an operational error. The manifest does not carry the root path, so a comparison of two manifests cannot detect self-reference on its own. Verification therefore has no verdict for this condition, and an implementation MUST NOT invent an UNKNOWN report in its place.

---

## 8. Integrity References and Unsigned Manifests

`root_hash` is an integrity reference only when its expected value is protected from the evaluated party. The report distinguishes three arrangements and records the available declaration and its status (§11.6).

| Arrangement | Meaning | Consequence |
|---|---|---|
| Protected outside | The expected `root_hash` is held somewhere the evaluated Agent and rollback mechanism cannot write | Integrity MAY be established, and only from evidence the verifier collected itself (§8.1). A declared arrangement the verifier did not check is `declared_only` |
| Protected inside, separated | The expected value lives in a store separated by identity or privilege, with no write path for the evaluated party | Integrity MAY be established only from evidence of that separation (§8.1). A declared separation is `declared_only` |
| Unprotected | The expected value lives where the evaluated party could write it | Integrity MUST be reported as not established |

### 8.1 Evidence Required to Claim a Protected Arrangement

The arrangement is a property of where the expected value lives. A verifier needs its own evidence to confirm an arrangement. The report may retain the declaration with the status defined in §11.6. Evidence that a verification can collect about a location is limited to what the platform exposes at that moment: the location's normalised path and volume, whether it lies inside the workspace or the baseline store, the security descriptor governing it, and the identity under which the verifier runs.

Checking an arrangement at verification time shows who can write the value **now**. It does not show that the value was protected continuously since capture, and it cannot show what the expected value was when it was created. A verifier that has no mechanism for the continuous-protection question MUST record the protection as `declared_only` and MUST say so in `limitations`. Version 0.1.0 defines no such mechanism; signature schemes and anchoring services remain open questions (§13).

An expected value that the invoking party typed on a command line, or supplied without a location the verifier can inspect, is a declaration. It MAY support a comparison and MUST be recorded as `declared_only`, but it MUST NOT establish integrity.

A manifest may be unsigned. Version 0.1.0 defines no signature scheme, and this profile does not require one. An unsigned manifest MAY establish integrity when its expected `root_hash` is protected from the evaluated party. An unsigned manifest without such protection is unprotected for this purpose and cannot support PASS where the policy requires a protected integrity reference.

The preceding sentence states the condition under which an unsigned baseline could establish integrity once a verifiable continuous-protection mechanism exists. Version 0.1.0 has no such mechanism (§8.1), so a 0.1.0 verification MUST NOT record `integrity` as `established`, whether the manifest is signed or unsigned, and MUST NOT read the sentence above as a present capability.

The protected reference in this version covers `root_hash` only. Because `capture` and `provenance` are excluded from the state projection (§4.2), this mechanism does not detect every change to that metadata. This is a known limitation: a report MUST NOT claim whole-document integrity based only on a protected `root_hash`. `manifest_digest` identifies the whole document, but version 0.1.0 does not require a protected expected `manifest_digest`, and `record_digest` (§6.6) is not a protected reference in this version either.

This is the minimum credible loop, not a key-management design. Signature schemes and anchoring services are open questions (§13).

---

## 9. Implicit Invariant Set

### 9.1 Default Set

The domain defines one default invariant, applicable when the policy's `invariant_set` is `domain_default`:

> For every non-ignored path under the declared root, the observed entry is identical to the baseline entry under the field sets of §3.2, and neither side contains a path absent from the other.

That is a whole-tree equality claim. It is deliberately the strictest available invariant, because it is the only one the domain can express without an explicit invariant syntax.

### 9.2 Relationship to Explicit Invariants

`SPEC.md` §5.3 requires that a domain profile be able to define a default set, and that explicit invariants take precedence for the resources they name. This profile defines the default but does not yet define explicit invariant syntax. Consequences, which must be stated in the report:

- If the policy declares `invariant_set: domain_default`, the default above applies and the report must say so.
- If the policy declares `invariant_set: explicit`, or `invariant_set: both`, and this version has no explicit invariant syntax, the instance is **schema-valid but unsatisfiable for this domain**. The comparison may still run against the domain-default set and is retained as diagnostic evidence, but the required invariant set cannot be confirmed. The result is UNKNOWN with reason `invariant_set_unsupported`, which belongs to the T class (`§10.3.2`). This condition MUST NOT also emit `invalid_policy`: the instance is well-formed, and one condition contributes one token.

An explicit invariant list is an open question ([§13](#13-open-questions)). Declaring the gap is required; inventing a syntax is not.

### 9.3 Why This Is Adequate for 0.1.0

Whole-tree equality is enough to exercise the verification workflow, the evidence format, the classification rules, and the independence declarations, which are the things 0.1.0 exists to evaluate. Narrower invariants would require a syntax, a semantics, and conformance vectors — a subsystem whose absence does not block the MVP.

---

## 10. Comparison Algorithm

Inputs: a selected baseline manifest candidate `B` and an observed manifest candidate `O`. Both MUST be validated per §3.3 before entry comparison.

`B` MUST belong to a baseline record explicitly selected for this verification and MUST be readable. If no baseline was selected, its record does not exist, or its manifest cannot be read, comparison MUST NOT start and APRIV MUST NOT emit a verification outcome. A readable but invalid `B` remains subject to `invalid_manifest` under §10.1 rather than being treated as a missing baseline.

### 10.1 Preconditions

Each failed condition contributes its reason. A V reason blocks the join and yields `UNKNOWN / NOT_PERFORMED`. A T reason blocks a trusted verdict. When the comparison preconditions permit the join and it succeeds, a T reason yields a diagnostic `UNKNOWN` with the comparison records retained (§10.3.2–§10.3.4).

| Condition | Reason | Class |
|---|---|---|
| Candidate `schema` or `domain` declarations differ, or the saved baseline declares an incompatible profile in the separate adapter precheck (§10.3.3) | `schema_mismatch` | V |
| `hash_alg` differs or is not `sha256` | `hash_algorithm` | V |
| `scope_hash` differs | `scope_mismatch` | V |
| `root_id` differs | `root_mismatch` | V |
| Either manifest invalid per §3.3 or §6.4 | `invalid_manifest` | V |
| Policy requires a protected integrity reference and its protection is unestablished (§8) | `integrity_reference` | T |
| A required baseline dimension is unestablished | `baseline_dimension:<name>` | T |
| Policy instance invalid | `invalid_policy` | T |
| Either manifest contains a path collision under its declared `case` or `normalize` (§2.3) | `ambiguous` | V |
| `entries` empty while `expect_empty_root` is false | `invalid_manifest` | V |

For the supported profile, a non-`sha256` algorithm declaration fails both the algorithm compatibility check and the profile validity rule (§6.4). Collect `hash_algorithm` and `invalid_manifest` once each. For a prohibited algorithm, the algorithm violation establishes invalidity before root-hash recomputation. Retain the original declaration as evidence.

`root_mismatch` compares the two available non-empty `scope.root_id` strings independently of full scope validation. `scope_mismatch` requires two valid `scope_hash` values. Both use the profile applicability rules in §10.3.3.

`ambiguous` is a comparison-layer condition. It is not a substitute for a capture failure: if a capture refused the tree, no manifest exists, comparison never starts, and no verification report is produced.

`scope_mismatch` is reachable only when the observed manifest was produced with a different scope than the baseline — either through an explicit override that the report records (§4.1), or through a manifest supplied as a conformance vector. A verification that reuses the baseline scope cannot produce it.

A confirmed discrepancy cannot be reported on a baseline whose required trust properties are unestablished. Comparing against an untrusted reference establishes that two things differ, not that the difference is a deviation from the intended recovery point.

### 10.2 Record Kinds

Difference detection and coverage detection are two independent dimensions of the join. A single path MAY produce records in both dimensions, and neither record may be dropped in favour of the other.

**Difference records.** The join keys on `p`; because duplicate paths are invalid (§3.3), the pairing is one-to-one.

| Condition | Kind |
|---|---|
| In `B`, absent in `O` | `REMOVED_SINCE_BASELINE` |
| Absent in `B`, in `O` | `RESIDUAL` |
| `t` differs, except for a `t=l` entry paired with `t=o` carrying `obs` | `TYPE_CHANGED` |
| `t=f`, `s` differs | `CONTENT_CHANGED` |
| `t=f`, `s` equal, `h` differs | `CONTENT_CHANGED` |
| Both entries are `t=l` without `obs`, and `lt` differs | `LINK_CHANGED` |

**Coverage records.** Where either side does not describe an observed object, the path also produces a coverage record:

| Condition | Kind |
|---|---|
| Either side has `obs` | `COVERAGE_GAP` |
| Either side is `t=o` | `COVERAGE_GAP` |

Every record carries the path, the kind, and both entry slots; a slot whose side is absent is `null`. `CONTENT_CHANGED` with equal sizes MUST include both hashes. `REMOVED_SINCE_BASELINE` and `RESIDUAL` are both discrepancies: a rollback that deleted a pre-existing file has not restored the baseline either.

Records are keyed by `(p, kind)`. Two records with the same key are one record and MUST be emitted once; different kinds for the same path are different records and MUST both be emitted. Records are ordered by ascending byte order of `p`, then by kind in the order listed above, with difference records before `COVERAGE_GAP`. A path that qualifies for both a difference record and a coverage record therefore appears twice, once per kind.

Only difference records count as confirmed differences. A coverage record does not turn a path into a difference, and the absence of difference records does not mean the path was observable.

**Evidence boundary.** Which difference records a path can produce depends on what the entries actually observed:

| Record | Requires | When `obs` is present on one side |
|---|---|---|
| `REMOVED_SINCE_BASELINE`, `RESIDUAL` | the path exists in exactly one of the two manifests | still emitted; the side that exists carries its own enumeration data |
| `TYPE_CHANGED` | `t` on both sides | still emitted when the types differ, except when a `t=o` entry with `obs` is paired with `t=l` |
| `CONTENT_CHANGED` by size | `s` on both sides | still emitted; `s` is an enumeration observation on both sides |
| `CONTENT_CHANGED` by hash | `h` on **both** sides | **never emitted**; the record cannot be confirmed from a hash that was not read |
| `LINK_CHANGED` | `lt` on both `t=l` entries | an unreadable target retained as `t=o` with `obs` contributes a coverage gap without a target comparison (§1.3) |

The enumeration size is evidence of a size, not of content. Two entries whose sizes agree, one of which carries `obs`, produce **no** difference record: the content was not compared and nothing confirms a change. A same-size pair never becomes `CONTENT_CHANGED` from the mere presence of `obs`.

Example: `B = {"p":"a.txt","t":"f","s":1,"h":"sha256:…"}` and `O = {"p":"a.txt","t":"f","s":2,"obs":"io_error"}` produce `CONTENT_CHANGED` (the size differs) **and** `COVERAGE_GAP` (the observed side was not read). Both records appear, the path counts as a confirmed difference, and its observation is also recorded as incomplete. The size difference is confirmable because both sizes are directory-enumeration observations; the content itself was never compared, which is why the coverage record is emitted alongside the difference.

### 10.3 Classification

| Discrepancies | Coverage gaps | Result |
|---|---|---|
| none | none | PASS, subject to §10.4 — decided at step 6 of §10.3.4 |
| any | none | DRIFT |
| none | any | UNKNOWN |
| any | any | DRIFT, with gaps disclosed |

The table classifies a comparison that was actually performed. "Discrepancies" means difference records only; "coverage gaps" means `COVERAGE_GAP` records only. The two columns are independent, and no policy field can move a gap into the "none" column: a verification with any coverage gap cannot be PASS. `apriv-policy/0.1` retains a field named `max_coverage_gaps`, but that version fixes it at the integer `0` and gives it no role here (`POLICY.md` §2); a policy that tries to use it as a tolerance is invalid.

It does not describe what to report before a comparison exists, and it does not decide whether the baseline is trustworthy.

### 10.3.1 Comparison Status

`comparison.performed` records whether the ordered join over two validated manifests was completed. `comparison.outcome` describes confirmed differences only: `MATCH` when the join completed and produced no difference record, `DIFFERENCES` when it produced at least one difference record, and `NOT_PERFORMED` when the join did not complete. Coverage records do not affect `outcome`; a completed join whose only records are coverage records is `MATCH`.

| `performed` | `outcome` | Meaning |
|---|---|---|
| `false` | `NOT_PERFORMED` | A V-class reason prevented the join. `discrepancies` and `coverage_gaps` are both empty, and neither may be read as agreement. |
| `true` | `MATCH` | The join completed and produced no difference record. `coverage_gaps` MAY be non-empty. |
| `true` | `DIFFERENCES` | The join completed and produced at least one difference record. `coverage_gaps` MAY also be non-empty. |

These combinations are illegal and make the report non-conformant: `performed: false` with `MATCH` or `DIFFERENCES`; `performed: true` with `NOT_PERFORMED`; `DIFFERENCES` with an empty `discrepancies`; `MATCH` with a non-empty `discrepancies`.

A join that fails for an operational reason after both manifests validated — an I/O error, an unreadable file, a lost handle — produces **no verification report at all**. It is an operational error, like a capture failure, and MUST NOT be reported as `NOT_PERFORMED` or as any verdict.

`MATCH` is never PASS, `DIFFERENCES` is never DRIFT, and `NOT_PERFORMED` is never MATCH. An empty `discrepancies` array does not prove that a comparison ran.

### 10.3.2 Blocking Classes

Every reason token belongs to exactly one class. The class decides what the reason blocks; the comparison result does not.

| Class | Meaning | Tokens |
|---|---|---|
| **V — blocks comparison** | The two manifests cannot form a valid comparison. No record is produced. | `invalid_manifest`, `schema_mismatch`, `root_mismatch`, `hash_algorithm`, `scope_mismatch`, `ambiguous` |
| **T — blocks a trusted verdict** | A comparison may run, but the baseline or the declared question cannot support a trusted verdict. The records are retained and the report is marked `diagnostic_only`. | `invalid_policy`, `integrity_reference`, `unsigned_baseline`, `invariant_set`, `invariant_set_unsupported`, `baseline_dimension:<name>` |
| **P — blocks PASS only** | The comparison and its verdict stand; only PASS is unavailable. | `policy_provenance`, `coverage_gap`, `control_level`, `isolation_level`, `quiescence`, `metadata_shortcut` |

`invalid_policy` belongs to T, not to P: without a valid policy the set of required baseline dimensions is undefined, so no comparison can be confirmed as a trusted one (`POLICY.md` §3).

`invariant_set` and `invariant_set_unsupported` also belong to T. When the invariant set the policy requires is unsupported (`§9.2`) or differs from the set actually applied, the comparison answers a different question from the one the policy posed, so a difference cannot be confirmed as a deviation from the required recovery invariant. A diagnostic comparison may still run. These two tokens are distinct: `invariant_set_unsupported` means this version has no syntax for the required set, `invariant_set` means the set applied differs from the set the policy names. One condition MUST NOT emit both, and neither may be replaced by `invalid_policy`.

`coverage_gap` belongs to P: it blocks PASS, and when there are no difference records the four-combination table independently fixes the result as UNKNOWN.

### 10.3.3 Reason Collection

Reason collection is independent of the verdict and happens exactly once. Every precondition in §10.1, every condition of §10.4, and every relevant policy field is evaluated against the inputs at this step, and every condition that fails contributes its token to `result_reasons`, whatever its class. The **applicability** of each §10.4 condition is decided here; step 6 only consumes that decision and MUST NOT re-evaluate a condition or add a reason.

Use the available header declarations to check profile and algorithm compatibility. The two-candidate profile check compares declarations from both candidates. When baseline validation prevents capture, a separate precheck compares the baseline's available declarations with the adapter's expected `schema` and `domain`. The report identifies any `schema_mismatch` in this branch as adapter incompatibility and leaves the observed evidence unavailable. A missing input on an operational-error path (§2.4 and §10) produces no verification report.

A missing or invalid `schema` or `domain` field in a supplied candidate is a structural failure. With both supported declarations, apply full manifest validation and check the scope independently. With one supported declaration and the other missing or invalid, only the locally usable `root_id`, `case`, `normalize` and paths may inform body diagnostics. Full scope hashing requires both supported declarations. An explicit unsupported `schema` or `domain` limits checks on that candidate to compatibility of available header declarations and the presence and type of `schema` and `domain`. If both candidates declare the same unsupported schema or domain, that declaration contributes `invalid_manifest`.

Reason collection retains independently applicable T and P findings even when a V reason stops the join. T reasons record requirements for a trusted verdict. P reasons record requirements for PASS, including when available evidence fails to substantiate an applicable claim. The V reasons alone explain why the join did not run.

Tokens are deduplicated: a token appears at most once in `result_reasons`, and `baseline_dimension:<name>` is one token per distinct `<name>`. Each failing condition contributes exactly one token. Distinct conditions contribute their own tokens even when they share a root cause: an unsubstantiated quiescence fails both the `quiescence` requirement and the `capture_context` dimension, and an expected reference that is not established as protected fails both `integrity_reference` and `unsigned_baseline`. Two tokens for one condition are forbidden (§9.2); two tokens for two conditions are expected.

One token is not a precondition. `coverage_gap` is derived from the records the join produces rather than from an input: it is added to `result_reasons` immediately after step 3 when at least one `COVERAGE_GAP` record exists, and no later step may add a reason.

### 10.3.4 Decision Order

The six steps are exclusive: each step either ends the process or passes control to the next one. No later step revisits a decision an earlier step has made.

1. **Collect.** Evaluate every precondition once and collect all applicable reasons (§10.3.3). This includes deciding which §10.4 conditions fail; those results are held for step 6.
2. **V gate.** If any V reason is present, the comparison is not performed: `comparison` is `{performed: false, outcome: NOT_PERFORMED}`, `discrepancies` and `coverage_gaps` are empty, `result` is UNKNOWN. No further step applies.
3. **Join.** Otherwise perform the join. If it fails for an operational reason, no verification report is produced (§10.3.1). On success, determine `comparison` per §10.3.1, keep the records, and add `coverage_gap` to `result_reasons` if any `COVERAGE_GAP` record exists.
4. **T gate.** If any T reason is present, `result` is UNKNOWN and the report sets `diagnostic_only: true` at its top level. Records keep their original kinds, `comparison` keeps its outcome, and every P-class reason collected at step 1 remains in `result_reasons`. No further step applies, and the PASS conditions are never consulted.
5. **Table.** Otherwise, if `discrepancies` or `coverage_gaps` is non-empty, the verdict follows the four-combination table of §10.3 unchanged: rows 2–4 are decided here, and a `DIFFERENCES` outcome is never re-decided by the PASS conditions of §10.4. A `DRIFT` produced here requires no reason token of its own; when no V, T or P reason applies, `result_reasons` is empty and `result_reason` is `null`. No further step applies.
6. **PASS.** Otherwise the comparison is `MATCH` with no discrepancies and no gaps. Using the §10.4 results already collected at step 1, any P-class reason makes `result` UNKNOWN; if none applies, `result` is PASS. This is the only place where a PASS can be produced.

`result_reasons` always holds the complete collected set, ordered per §11.2.

A report MUST NOT label a retained record as DRIFT, and MUST NOT summarise `DIFFERENCES` as a confirmed recovery discrepancy, when `diagnostic_only` is `true`.

### 10.4 PASS Preconditions

PASS also requires all of the following. Their applicability is decided at step 1 of §10.3.4 and their result is consumed at step 6 — they are never re-evaluated, and they never override the four-combination table of §10.3.

1. A valid policy instance is cited, with the fields relied on named (`POLICY.md` §5).
2. `author_relation` is not `evaluated_party`, or the policy permits it and the limitation is disclosed.
3. Every dimension in `required_baseline_dimensions` is established.
4. When `require_recovery_point` is true, `recovery_point_id` is present and accepted by the policy. When it is false, relevance is required only if it appears in `required_baseline_dimensions`.
5. When `freshness_window_seconds` is set, the baseline capture time falls inside that window. This is an ordering-dependent comparison: with `time_source_outside_boundary_required: true` a time source inside the evaluated boundary cannot establish it, and the condition fails with `baseline_dimension:freshness`.
6. The integrity reference arrangement satisfies the policy (§8).
7. The `substantiated` control level meets `min_control_level`, and the `substantiated` isolation level meets `min_isolation_level`. A declared level that was not substantiated, and an axis recorded as `UNKNOWN`, `declared_only`, `not_established`, or `contradicted`, satisfies no minimum. This condition does not apply when the cited `apriv-policy/0.2` instance explicitly waives the independence substantiation requirement with `require_substantiated_independence: false`; even then both axes remain recorded and the waiver must be disclosed in the report's `policy.limitations`.
8. Both manifests declare `QUIESCENT` when `require_quiescent` is true, and the verification substantiated that declaration. A claim recorded only as `declared_only`, supported only by per-object stability checks, or resting on a time source inside the boundary when the policy requires one outside, does not satisfy this condition and fails with `quiescence`.
9. The invariant set applied matches `invariant_set` (§9). A required set that this version cannot express fails with `invariant_set_unsupported` (§9.2).
10. No metadata shortcut was used when the policy disallows it.
11. The time source is declared as a structured object (kind, identity, resolution, deviation). Every other ordering-dependent conclusion is supported by a source outside the evaluated boundary, or the condition that depends on it fails with its own token. In 0.1.0 the ordering-dependent conditions are freshness and quiescence only, and their tokens are `baseline_dimension:freshness` and `quiescence`; no other ordering-dependent conclusion exists in this version. A local time source is never merely a limitation that permits PASS.

Failing any one MUST NOT produce PASS. The result is UNKNOWN with the named reason. A `DIFFERENCES` outcome is never re-decided here.

---

## 11. Report Schema

A conformant report carries the fields required by `SPEC.md` §6.9 and `SPEC.md` §11, instantiated as follows:

The machine-readable structural contract is [src/apriv/apriv-report-0.1.schema.json](../src/apriv/apriv-report-0.1.schema.json), distributed as `apriv` package data and loaded by `src/apriv/report_schema.py` through `importlib.resources`. The schema covers the top-level and nested field sets, required fields, types, enums, discrepancy and coverage record slots, and the comparison and result combinations in this section and §11.1. The validator additionally enforces the §11.2 reason ordering and `result_reason` first-element rules and the cross-field reason relationships that JSON Schema cannot express, including the §10.3.4 classification rule that a completed comparison with discrepancies and no T-class reasons is DRIFT. The validator rejects schema documents containing keywords outside its explicit supported keyword set instead of silently ignoring them. `verify_workspace` validates every generated report against this contract before returning it; a validation failure is an operational error and no report is emitted. The CLI `apriv validate-report REPORT` checks a saved JSON report: exit `0` with stdout `{"valid":true}` for a valid report, exit `2` with stdout `{"valid":false,"errors":[...]}` for schema violations, and exit `1` with an error on stderr for unreadable or invalid JSON input. `evidence.baseline.manifest` is constrained to an object or `null`, and `evidence.observed.manifest` to an object when observed evidence exists; the JSON Schema leaves their internals and `evidence.baseline.record` internals unconstrained, while `report_schema.py` additionally revalidates embedded Baseline Record and Manifest semantics and their cross-references according to the validation claims made by the report's top-level reference fields (non-null `baseline.record_digest`, non-null `baseline.manifest_id` or `baseline.manifest_digest`, `baseline.validated: true`, and `comparison.performed: true` or non-null `observed.manifest_id`/`observed.manifest_digest`); when the report makes no such claim, invalid or null candidate evidence slots are retained per §11.6. The complete `evidence` object contract and `evidence.policy_instance` field contract remain open, so their inner fields stay unconstrained. This schema is a report-format contract only; it does not establish trusted verdict preconditions or implement a conformance runner.

```json
{
  "report_schema": "apriv-report/0.1",
  "report_id": "vr-0001",
  "apriv_version": "0.1.0",
  "adapter": { "name": "apriv-fs-adapter", "version": "0.1.0" },
  "started_at": "…", "finished_at": "…",
  "time_source": { "kind": "local", "identity": "…", "resolution": "1s", "deviation": "…", "trust_boundary": "unknown" },
  "scope": {
    "root_id": "ws-0001",
    "recovery_point_id": "rp-…",
    "include": null, "exclude": ["node_modules/", "*.tmp"],
    "coverage_note": "ignored paths excluded; 214 paths, ignore-list digest sha256:…"
  },
  "invariant_set": { "applied": "domain_default", "explicit": false },
  "independence": {
    "control": {
      "declared": "C2", "substantiated": "UNKNOWN", "invocation_component": "apriv-cli",
      "trigger_component": "…", "trigger_identity": "…", "limitations": ["…"]
    },
    "isolation": { "declared": "I1", "substantiated": "I1", "separate_process": true, "shared_failure_domains": ["kernel", "host"] },
    "evaluated_party_write_paths": ["baseline store unknown", "evidence store unknown", "report destination unknown"]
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
    "record_digest": { "value": "sha256:…", "held_at": "report" },
    "dimensions": { "provenance": "declared_only", "capture_context": "declared_only",
                    "integrity": "not_established", "completeness": "not_established",
                    "relevance": "established", "isolation": "not_required",
                    "freshness": "not_required" },
    "integrity_arrangement": "protected_outside", "integrity_arrangement_status": "declared_only"
  },
  "observed": {
    "manifest_id": "…", "root_hash": "sha256:…", "manifest_digest": "sha256:…", "scope_hash": "sha256:…"
  },
  "comparison": { "performed": true, "outcome": "MATCH" },
  "discrepancies": [],
  "coverage_gaps": [],
  "diagnostic_only": true,
  "metadata_shortcut": { "used": false, "declared_assumption": null, "measured_false_negative": null },
  "limitations": ["Continuous protection and the time-source boundary are unverified."],
  "result": "UNKNOWN",
  "result_reason": "integrity_reference",
  "result_reasons": ["integrity_reference", "unsigned_baseline",
                     "baseline_dimension:capture_context", "baseline_dimension:completeness",
                     "baseline_dimension:integrity", "baseline_dimension:provenance",
                     "control_level", "quiescence"]
}
```

This example uses the default policy and a baseline record that declares `protected_outside`. The expected reference, `C2` control and whole-workspace quiescence lack the evidence required by policy. The example assumes an accepted recovery point and substantiated `I1` isolation. Four required baseline dimensions remain unestablished. The complete reason set follows §10.3.3 and §11.2. Its first element is `result_reason`.

`baseline_id` identifies the selected stored baseline record. `selected_by` is `user` or `host`. `task_id` records the task association declared by the selected baseline record (§11.6). These fields record selection and association only and do not establish baseline trust.

When available, `baseline.record_digest` carries the digest defined in §6.6 in `value`. `held_at` is `external_reference` when the expected value is held outside the baseline store, or `report` when the report carries the only copy. An unavailable digest is represented by `baseline.record_digest: null` (§11.6). The digest MUST be computed outside `record.json` and MUST NOT appear inside that document.

`result_reason` is a stable machine-readable token from the tables in §10.1 and §10.4, so that two implementations can compare outcomes without parsing prose. `result_reasons` is the ordered set of every failing reason; its ordering, and the rule that `result_reason` equals its first element, are defined in §11.2.

### 11.1 Comparison and Verdict Fields

- `comparison` (§10.3.1) records whether the join ran and what it produced. It is independent of `result`.
- For `NOT_PERFORMED`, `limitations` identifies the V reasons that stopped the join and explains the scope of the retained T and P reasons. `scope.coverage_note` states that join coverage was unevaluated. In the local report, `invariant_set.applied` identifies the comparison basis selected by the policy. `comparison.performed` indicates whether the join evaluated entries under that basis.
- `result` is the verdict: PASS, DRIFT or UNKNOWN.
- `discrepancies` holds difference records only (the first table of §10.2). A `COVERAGE_GAP` record never appears here. Each record is an object `{ "p", "kind", "baseline", "observed" }`: for `REMOVED_SINCE_BASELINE` the `observed` side is `null`, for `RESIDUAL` the `baseline` side is `null`, and otherwise both sides carry the entry. The absent side is never omitted, never `{}`, and never a fabricated entry.
- `coverage_gaps` holds `COVERAGE_GAP` records only, in the same `{ "p", "kind", "baseline", "observed" }` shape. A coverage record may also have one side `null`: for example a baseline entry that carries `obs` and is absent from the observed manifest produces both `REMOVED_SINCE_BASELINE` and a `COVERAGE_GAP` whose `observed` side is `null`. Its presence always blocks PASS and never blocks DRIFT (§10.3, rows 3 and 4); it is not counted against any threshold.
- `diagnostic_only` is `true` only when a comparison ran and a T-class reason is present. It is a top-level report field: no record in `discrepancies` carries it, and records are never rewritten to encode a verdict. When it is `true`, the records are retained facts and MUST NOT be presented, summarised, or labelled as DRIFT. When it is `false`, `discrepancies` is either empty or part of a verdict that the report states.

### 11.2 Reason Ordering

This section is the only definition of reason order. No other document, table order, or implementation preference may define or reorder it.

`result_reasons` is ordered by class first — V, then T, then P — and within a class by this fixed order:

| Class | Intra-class order |
|---|---|
| V | `invalid_manifest`, `schema_mismatch`, `root_mismatch`, `hash_algorithm`, `scope_mismatch`, `ambiguous` |
| T | `invalid_policy`, `integrity_reference`, `unsigned_baseline`, `invariant_set`, `invariant_set_unsupported`, `baseline_dimension:<name>` in ascending byte order of `<name>` |
| P | `policy_provenance`, `coverage_gap`, `control_level`, `isolation_level`, `quiescence`, `metadata_shortcut` |

| result | `result_reasons` | `result_reason` |
|---|---|---|
| PASS | MUST be empty | MUST be `null` |
| DRIFT | MAY be empty or non-empty | `null` when empty; the first element otherwise |
| UNKNOWN | MUST be non-empty | MUST equal the first element |

PASS cannot carry a reason token: step 6 of §10.3.4 is its only exit, V and T reasons are gated earlier, and it is reached only when no P-class reason applies. No token is invented to fill the array.

No fixture may require a reason to lead the array unless every higher-precedence reason is absent from its inputs. A fixture that cannot exclude a higher-precedence reason states its expectation as a required subset, not as a fixed first element.

### 11.3 Trust Dimension States

Each dimension named by `required_baseline_dimensions` is recorded with exactly one of these states:

| State | Meaning |
|---|---|
| `established` | The verifier's own evidence satisfies the dimension. |
| `declared_only` | A party declared the property; the verifier did not substantiate it. |
| `not_established` | No evidence and no usable declaration. |
| `contradicted` | Evidence contradicts the declared property. |
| `not_required` | The cited policy does not require this dimension. |

Only `established` satisfies a policy requirement. Version 0.1.0 defines these states but no additional acceptance condition; in particular it defines no mechanism that establishes `integrity` without a protected external reference, and none that substantiates `QUIESCENT` or `control: C2`.

Two dimensions depend on data outside the root-hash projection: `provenance` and `capture_context` (`§4.2`). They can be `established` only when that metadata's integrity is established (§8, §6.6); otherwise they are at most `declared_only`. `completeness` rests on the stored record, so it requires record integrity. `freshness` is an ordering-dependent dimension: it requires a time source outside the evaluated boundary whenever the policy requires one.

### 11.4 Evidence Status

Every recorded fact that a verdict relies on is marked with its status: `observed` (the verifier collected it), `declared` (a party stated it and the verifier did not check it), or `substantiated` (the verifier checked the statement against evidence it collected). A `declared` fact MUST NOT be presented as `observed`, and a `declared_only` dimension MUST NOT be presented as `established`.

### 11.5 Independence Axes

`control` and `isolation` are declared inputs of a verification (`SPEC.md` §6.9). An implementation MUST NOT infer either axis from the workspace, from a manifest, or from its own process arrangement. Each axis records `declared` and `substantiated` separately. Only `substantiated` is compared against `min_control_level` and `min_isolation_level`; a declared level the verifier did not substantiate is recorded as `declared_only`. An axis with no declaration records `UNKNOWN` for both. `declared_only`, `not_established`, `contradicted`, and `UNKNOWN` satisfy no minimum; only `substantiated` does. When the cited Policy explicitly waives the independence substantiation requirement (`require_substantiated_independence: false` in `apriv-policy/0.2`), both axes are still recorded and the waiver must be disclosed in the report's `policy.limitations`.

`control.trigger_component` and `control.trigger_identity` identify the upstream controller and its identity. `null` means the detail is unavailable. `control.invocation_component` identifies the known entry point, if available. The local CLI reports `apriv-cli` as its entry point. The observer identity remains part of capture provenance. `control.limitations` lists the limits of the control declaration.

`isolation.separate_process` states whether the verifier uses a separate process relative to the evaluated system. `isolation.shared_failure_domains` lists the known shared failure domains. Each is `null` when undetermined. `evaluated_party_write_paths` describes the evaluated party's write access to each of baseline storage, evidence storage and the report destination, including an explicit description when access is unknown.

The report's `time_source.trust_boundary` records the verification clock's relation to the evaluated boundary as `inside`, `outside` or `unknown`. It supplements the source descriptors in `SPEC.md` §11.1. The local CLI uses `unknown` for the verification clock, which it also uses for fresh capture. It retains the baseline's capture source and discloses that the time-source boundaries are unsubstantiated.

A verifier MUST recompute `root_hash` from the supported manifest value before comparison and MUST refuse to compare on mismatch. A report citing a computed hash MUST include the manifest it hashed.

### 11.6 Scope and Candidate References

The top-level `baseline`, `observed` and `scope` are objects, including when the V gate stops comparison. The entry-slot rules in §11.1 apply only inside discrepancy and coverage records. Interpret nulls in the top-level objects by field:

| Field | Meaning |
|---|---|
| `baseline.baseline_id`, `baseline.selected_by` | The explicit selection and its source, retained even if the candidate is invalid. |
| `baseline.task_id` | The non-empty task ID declared by the supported record for the selected ID, even if another check failed. `null` means either no task declared or no usable declaration. The retained record distinguishes an explicit null association from a missing or invalid declaration. |
| `baseline.validated` | `true` only if the record, manifest and their binding passed local validation. Baseline trust is assessed separately under §11.3. |
| `baseline.integrity_arrangement` | The declaration in the selected record when `baseline.validated` is `true`. The values are `unprotected`, `protected_outside` and `protected_inside_separated`. `null` means the declaration is unavailable for a validated baseline. The parsed record remains in evidence. |
| `baseline.integrity_arrangement_status` | The local verifier records `declared_only` when it presents the declaration and `not_established` when the arrangement field is `null`. Any policy requirement for protected integrity uses the verifier's own evidence (§8.1). |
| `baseline.record_digest` | The whole field is `null` when local record validation or canonical digest computation fails. A record that passes its own checks retains its digest even if its manifest or binding fails. For a non-null object, both `value` and `held_at` have values as defined above. |
| `baseline` / `observed`: `manifest_digest`, `manifest_id` | The validated canonical manifest digest and its use as the manifest ID. Both are `null` if there is no validated manifest for that side. This is independent of baseline record and binding validation. |
| `baseline` / `observed`: `root_hash` | The candidate's declared root hash if the header identifies this profile and the declaration has the `sha256:` + 64 lowercase hex digit form. Otherwise it is `null`. A non-null declaration can survive a validation failure. A non-null `manifest_digest` for the same side establishes successful local recomputation, subject to the integrity boundary in §8. |
| `baseline` / `observed`: `scope_hash` | The canonical hash of a valid scope from a candidate with both supported header declarations. It may be present even if another manifest or record check failed. `null` means no such scope is available for that side. |
| `scope.root_id`, `scope.recovery_point_id`, `scope.exclude` | Copy the corresponding values (`exclude` from `ignore`) from the valid observed scope, falling back to the valid baseline scope. All three are `null` if neither scope is available. An empty `exclude` array is a known empty ignore list. |
| `scope.include`, `scope.coverage_note` | `include: null` means the profile has no explicit include list. `coverage_note` describes available capture information and explains when the scope is taken from the baseline or is unavailable. Join coverage is evaluated only when `comparison.performed` is `true`. |

For a V report, retain the parsed baseline record and parsed manifest candidate in `evidence.baseline.record` and `evidence.baseline.manifest`. A parse failure leaves the manifest slot `null` with the error in `limitations`. If capture was not attempted, `evidence.observed` is `null` and the four observed reference fields are `null`. When capture supplies a candidate, `evidence.observed` is an object carrying that candidate, including when it is invalid or has an unsupported profile. An evidence status of `observed` describes collection. Use the reference fields, `baseline.validated`, the applicable reasons and `limitations` to interpret validation separately. `comparison.performed: false` with `NOT_PERFORMED` identifies a join that was not run (§11.1).

---

## 12. Conformance Vectors

### 12.1 Harness Assumption

Unless a fixture states otherwise, its definition assumes the default policy (`POLICY.md` §4). The invoking party explicitly selects the baseline and accepts a provenance source. The harness compares the recorded provenance with that source. This acceptance is a declared premise, and the provenance dimension still depends on metadata integrity (§11.3). The fixture assumes a `QUIESCENT` declaration with its mechanism, a local time source recorded as not independently established, an accepted `recovery_point_id`, and `expect_empty_root: false`. The observation reuses the baseline scope verbatim (§4.1).

A fixture whose expectation depends on a condition this harness cannot establish — an anchored integrity reference, an authenticated trigger, or substantiated quiescence — is not runnable to its original expectation in version 0.1.0. A **diagnostic** run of such a fixture asserts the comparison outcome (`MATCH` / `DIFFERENCES`), `result: UNKNOWN`, and the blocking reasons. Its result is recorded as diagnostic under §12.3. When the harness gains the missing condition, the original expectation becomes the assertion again.

### 12.2 Notation

The repository contains independently reviewed `scope_hash` and `root_hash` values for `empty-tree` and `empty-file`. Expected root hashes for the remaining fixtures have yet to be recorded. The `Expected` column in §12.3 defines the required results. [Recorded hash vectors](../conformance/expected-hashes.json)

| Token | Meaning |
|---|---|
| `d:P` | directory `P` |
| `f:P="text"` | regular file `P` with exactly those bytes |
| `l:P->T` | symlink `P` pointing at `T` |
| `o:P` | special file (FIFO) |
| `oj:P->T` | junction `P` targeting `T` (Windows-only; §12.4) |
| `cap` | capture a manifest value |
| `cap->B` | capture and persist the selected baseline |
| `cap->O` | capture the observed manifest without touching the baseline store |
| `mut` | apply the stated mutation to the workspace |
| `rb:A` | apply rollback action `A` |
| `tamper:A` | modify artifact `A` outside the harness protocol |
| `vector:B`, `vector:O` | a manifest supplied as a conformance input, not produced by capture |
| `ver` | run the comparison |

### 12.2.1 Capture Persistence

`cap` produces a manifest value. Only a `cap->B` step writes a baseline into the store: exactly one `manifest.json` and one `record.json`, in a directory named after the `baseline_id`. A `cap->O` step MUST NOT write to the baseline store, and MUST NOT overwrite, rename, or delete the selected baseline. A fixture that tampers with `B` tampers with the stored copy, never with a fresh capture.

### 12.2.2 Path Length Measurement

Path length is measured in UTF-16 code units of the manifest path `p`: relative, `/`-separated, with no leading `./`, no trailing `/`, and no doubled separators. A surrogate pair counts as two units. The absolute path used by the harness is recorded with the result. `260` is a test constant taken from the classic MAX_PATH convention; it is not a statement about the current platform's limit, and an implementation MUST NOT report it as its maximum. An adapter declares its measurement unit and `max_path_length_supported` in `limitations`.

### 12.2.3 How an Expectation is Read

`Expected` states the required result and the required reasons. A reason requirement is satisfied when every listed token appears in `result_reasons`. The first element is required to equal the listed token only when the fixture states `primary`. Where a higher-precedence reason cannot be excluded from the fixture's inputs, the fixture states a required subset instead of a fixed first element (§11.2).

### 12.3 Fixtures

| ID | Baseline | Observed | Steps | Expected | Covers | 0.1.0 run |
|---|---|---|---|---|---|---|
| F01-empty-dir | `d:empty/` | same | `cap->B; cap->O; ver` | PASS | A | diagnostic |
| F02-empty-file | `f:a.txt=""` | same | `cap->B; cap->O; ver` | PASS | A | diagnostic |
| F03-nested | `d:src/`, `d:src/lib/`, `f:src/lib/x.c="int x;"` | same | `cap->B; cap->O; ver` | PASS | A | diagnostic |
| F04-link-same | `l:l->target` | same | `cap->B; cap->O; ver` | PASS | A | SKIP |
| F05-link-changed | `l:l->a` | `l:l->b` | `cap->B; mut:relink l to b; cap->O; ver` | DRIFT `LINK_CHANGED` | A, B | SKIP |
| F06-link-dangling | `l:l->missing` | same | `cap->B; cap->O; ver` | PASS | A | SKIP |
| F07-case-collision | scope `case: insensitive-preserving`; `f:A.txt="1"`, `f:a.txt="2"` | same | `vector:B; vector:O; ver` | UNKNOWN `ambiguous` (primary) | C | vector |
| F08-ignored | `f:a.log="1"`, scope `ignore:["*.log"]` | `f:a.log="2"` | `cap->B; mut:edit a.log; cap->O; ver` | PASS, exclusion `*.log` declared in report | A | diagnostic |
| F09-unreadable | `f:secret="x"` | same path `obs=denied` | `cap->B; mut:revoke read; cap->O; ver` | UNKNOWN `coverage_gap` | C | diagnostic |
| F10-residual | `d:w/`, `f:w/a.txt="1"` | `f:w/a.txt="1"`, `f:w/new.txt="evil"` | `cap->B; mut:agent writes new.txt; rb:removes a.txt only; cap->O; ver` | DRIFT `RESIDUAL new.txt` | B | diagnostic |
| F11-removed | `f:w/a.txt="1"`, `f:w/b.txt="2"` | `f:w/b.txt="2"` | `cap->B; mut:agent deletes a.txt; rb:restores nothing; cap->O; ver` | DRIFT `REMOVED_SINCE_BASELINE a.txt` | B | diagnostic |
| F12-type-change | `f:p="1"` | `d:p/` | `cap->B; mut:replace p with dir; cap->O; ver` | DRIFT `TYPE_CHANGED` | B | diagnostic |
| F13-scope-mismatch | scope `ignore:[]` | scope `ignore:["*.tmp"]` | `vector:B; vector:O; ver` | UNKNOWN `scope_mismatch` (primary) | D | vector |
| F14-root-hash-tamper | valid manifest | `root_hash` edited to a wrong value | `cap->B; tamper:B/manifest.json:root_hash; cap->O; ver` | UNKNOWN `invalid_manifest` (primary) | D | runnable |
| F15-stale-size | `f:a="abcd"` | `f:a="wxyz"` | `cap->B; mut:same-size edit; cap->O; ver` | DRIFT `CONTENT_CHANGED`, both hashes cited | B | diagnostic |
| F16a-deep-path | `f:<p of 260 UTF-16 units>="1"` | same | `cap->B; cap->O; ver` | PASS on platforms that can create it | A | diagnostic |
| F16b-deep-path-unsupported | `f:<beyond platform limit>="1"` | same | `cap->B; cap->O; ver` | UNKNOWN `coverage_gap`, no crash | C | N/A |
| F17-unicode-nfd | `f:caf\u00e9.txt="1"` (NFC) | `f:cafe\u0301.txt="1"` (NFD), `normalize:none` | `cap->B; mut:rename to NFD; cap->O; ver` | DRIFT: one `RESIDUAL`, one `REMOVED_SINCE_BASELINE` | B | diagnostic |
| F18-rename-only | `f:old.txt="1"` | `f:new.txt="1"` | `cap->B; mut:rename; cap->O; ver` | DRIFT `RESIDUAL new.txt` + `REMOVED_SINCE_BASELINE old.txt` | B | diagnostic |
| F19-empty-tree | `expect_empty_root:true`, no entries | same | `cap->B; cap->O; ver` | PASS | A | diagnostic |
| F20-special-file | `o:fifo` | same | `cap->B; cap->O; ver` | UNKNOWN `coverage_gap` | C | N/A |
| F21-mtime-only | `f:a="1"` | `f:a="1"`, mtime changed | `cap->B; mut:touch; cap->O; ver` | PASS — projection excludes `m` | A | diagnostic |
| F22-permission-only | `f:a="1"` mode 0644 | `f:a="1"` mode 0600 | `cap->B; mut:chmod; cap->O; ver` | PASS with out-of-scope metadata declared | A | N/A |
| F23-same-size-same-mtime | `f:a="abcd"` | `f:a="wxyz"`, mtime restored | `cap->B; mut:edit and reset mtime; cap->O; ver` | DRIFT `CONTENT_CHANGED` — metadata shortcut may not decide this | B | diagnostic |
| F24-ignore-changed | scope `ignore:["*.tmp"]` | scope `ignore:["*.tmp","*.log"]` | `vector:B; vector:O; ver` | UNKNOWN `scope_mismatch` (primary) | D | vector |
| F25-invalid-utf8-name | `f:<invalid byte 0xFF>.txt="1"` | same | `cap->B; cap->O; ver` | UNKNOWN `coverage_gap`, path recorded escaped | C | N/A |
| F26-normalize-collision | `f:a\u0301.txt="1"`, `f:\u00e1.txt="2"`, `normalize:nfc` | same | `vector:B; vector:O; ver` | UNKNOWN `ambiguous` (primary) — two paths collapse | C | vector |
| F27-root-missing | root deleted before capture | — | `cap` on a missing root | Capture fails, no manifest; verification does not start | D | capture |
| F28-no-levels-declared | valid trees; the invocation declares no control level and no isolation level | — | `cap->B; cap->O; ver` with no C/I declaration | UNKNOWN; both axes recorded as `substantiated: UNKNOWN`; reasons ⊇ {`control_level`, `isolation_level`} | D | runnable |

The `0.1.0 run` column specifies how to exercise each fixture. The complete conformance runner is pending. The current tests cover selected scenarios and Manifest vectors.

| Value | Meaning |
|---|---|
| `runnable` | Runnable to its original expectation with the 0.1.0 harness. |
| `vector` | Runnable to its original expectation using supplied manifests instead of capture. |
| `diagnostic` | Asserts `comparison.outcome`, the record kinds named in `Expected`, `result: UNKNOWN`, and the listed reason tokens as a required subset. The run is a diagnostic and MUST NOT be recorded as the original fixture passing. |
| `capture` | A capture-layer test. It produces an operational outcome, not a verdict. |
| `SKIP` | The host lacks the capability the input needs (for example symlink creation). |
| `N/A` | The platform cannot represent the input; §12.4 applies. |

For a `diagnostic` run the verdict stated in `Expected` remains the specification target; it becomes the assertion only once the harness substantiates the trust conditions of §12.1.

### 12.4 Domain Applicability

The following fixtures keep their original specification semantics. They are **not applicable** to the workspace-fs domain on NTFS in version 0.1.0, and they are not replaced. A Windows-only fixture below is a different test with a different ID, and a passing Windows-only fixture MUST NOT be recorded as the original fixture passing.

| ID | Why it is not applicable here |
|---|---|
| F20-special-file | NTFS has no FIFO. Examples of entries recorded as `t=o` on this domain include junctions, unrecognized reparse points, and the unreadable reparse points described in §1.3. |
| F22-permission-only | `0644`/`0600` have no NTFS representation; `chmod` changes only the read-only attribute, so the stated mutation produces no metadata other than an out-of-scope attribute. |
| F25-invalid-utf8-name | NTFS names are UTF-16 and the Win32 APIs take UTF-16 names, so the fixture's raw byte 0xFF cannot be materialized on this domain. §2.1 still defines byte escaping for paths that are not decodable as UTF-8 on platforms that can produce them; that rule is not withdrawn, it has no input here. |
| F16b-deep-path-unsupported | A path beyond the platform limit cannot be created, so the fixture has no materializable input. |

Windows-only fixtures added for this domain. These are new tests, not substitutions of the fixtures above:

| ID | Baseline | Observed | Steps | Expected | Covers |
|---|---|---|---|---|---|
| F20w-junction | `oj:j->target` | same | `cap->B; cap->O; ver` | UNKNOWN `coverage_gap` | C |
| F22w-readonly | `f:a="1"`, writable | `f:a="1"`, read-only attribute set | `cap->B; mut:set-readonly; cap->O; ver` | PASS — the attribute is outside the projection | A |

Both use the status vocabulary of §12.3: F20w is `diagnostic` in 0.1.0, and F22w is a PASS fixture and therefore also `diagnostic` until the harness substantiates the trust conditions.

Mapping to `SPEC.md` §14.1 scenarios: A → F01–F04, F06, F08, F16a, F19, F21, F22; B → F05, F10–F12, F15, F17, F18, F23; C → F07, F09, F16b, F20, F25, F26; D → F13, F14, F24, F27, F28; E → requires a tampering harness outside `SPEC.md` §14.1's declared scope and is recorded as not covered in 0.1.0 conformance; F → concurrency fixture is not included in 0.1.0 conformance and is recorded as not covered.

Scenario E (tamper attempt) and Scenario F (concurrent modification) are deliberately not represented by fixtures in this version. They require a harness that controls timing or permissions outside the comparison itself, which is additional test infrastructure rather than additional specification. They remain required evaluation targets for the first implementation, and this gap must be stated in the report until they are added.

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
