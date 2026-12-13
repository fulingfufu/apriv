# APRIV

**Agent Post-Rollback Integrity Verifier**

> Don't trust the rollback report. Verify the real state.

**[中文版 README](README.zh-CN.md)**

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://www.apache.org/licenses/LICENSE-2.0)

**Status: early implementation.** Windows baseline capture and the first diagnostic verification fixture are working. USN, VSS, signature anchoring, external anchoring, databases and multi-agent coordination **do not exist** in this repository. See [docs/PRINCIPLES.md](docs/PRINCIPLES.md) for the current scope and development principles.

---

## The problem

AI Agents modify files, databases, configurations, and external resources while executing tasks. When an Agent makes a mistake, a rollback mechanism may attempt to return the system to an earlier state.

A rollback that reports success has not necessarily restored everything: modifications may remain, resources may be only partly restored, different resources may be restored inconsistently, and in some cases the result cannot be determined at all.

Verification therefore cannot consist of reading the rollback mechanism's own success report. It has to be independent of the component it evaluates, and it has to say what it does not know.

## What APRIV does

APRIV evaluates observed post-rollback state against a validated recovery baseline and a set of declared recovery invariants. It does not perform rollbacks, repair state, or replace recovery mechanisms.

Principles:

- **Read-only** — verification does not modify the state being verified.
- **Evidence-based** — every conclusion is supported by traceable evidence.
- **Fail-closed** — insufficient, conflicting, or stale evidence is never treated as success.
- **Explicit scope** — every conclusion states what it covered and what it did not.
- **Verifiable claims** — checked properties, assumed properties, and unestablished properties are kept distinct.

## Independence has two axes

Independence is not one property. Every verification declares both levels separately.

Control independence — who decides whether, when, and for how long the verification runs:

| Level | Meaning |
|---|---|
| C0 | Self-reported by the evaluated Agent or rollback component |
| C1 | Invoked by the Agent; the Agent can skip or abandon it |
| C2 | Coordinated by the Agent Host through lifecycle hooks |
| C3 | Triggered and managed outside the evaluated execution authority |

Isolation-domain independence — where the verifier and evidence live relative to the evaluated system:

| Level | Meaning |
|---|---|
| I0 | Same process or privilege domain |
| I1 | Separate process or account, shared host and kernel |
| I2 | Separate host or security domain, protected store or external anchor |

Neither implies the other. C3 with I1 does not resist a host-level adversary, and I2 with C1 is a verification the Agent can still skip. No combined label exists, and the earlier single-axis "L0–L3" labels are withdrawn.

## Results

| Result | Meaning |
|---|---|
| `PASS` | Declared scope checked, required invariants satisfied, evidence and policy requirements met |
| `DRIFT` | Valid evidence confirms a discrepancy from the declared recovery requirements |
| `UNKNOWN` | The available evidence cannot establish either outcome |

`UNKNOWN` is not `PASS`. A system is never declared recovered because verification was incomplete.

## A result a third party can recompute

APRIV reports are intended to be reproducible offline by someone who trusts neither the Agent nor the rollback mechanism. That requires the question itself to be fixed: manifest schema, path encoding and ordering, treatment of empty directories and symbolic links, ignore rules, hash algorithm and canonical serialization, and how a report references a baseline.

Those are defined in [docs/MANIFEST.md](docs/MANIFEST.md) for the first supported domain, a workspace file system.

## Relation to existing tools

Git, ZFS/Btrfs snapshots, AIDE or Tripwire, `rsync --dry-run`, and backup verification systems each address part of this problem: storing history, capturing state, comparing trees, detecting changes, or testing restores.

APRIV is not a file comparison tool. It is an attempt to specify the structured, evidence-based assessment of a recovery claim, including explicit declarations of baseline trust, control and isolation independence, verification scope, and uncertainty. Whether that positioning has practical value is a research question, not a claim in this repository. See [docs/SPEC.md](docs/SPEC.md) §13.

## Documentation

- [docs/SPEC.md](docs/SPEC.md) — specification 0.1.0, normative (English)
- [docs/SPEC.zh-CN.md](docs/SPEC.zh-CN.md) — Chinese translation of the specification, not normative
- [docs/MANIFEST.md](docs/MANIFEST.md) — workspace file-system domain profile: manifest schema, projection and root hash, implicit invariant set, comparison, report schema, conformance vectors
- [docs/POLICY.md](docs/POLICY.md) — `policy/0.1`: the acceptance thresholds every PASS is evaluated against
- [docs/PROGRESS.md](docs/PROGRESS.md) — current development status: what is implemented, what is not, and where work resumes
- [docs/PRINCIPLES.md](docs/PRINCIPLES.md) — development principles and the current MVP scope (governs when other documents conflict)

The normative documents are English. `SPEC.zh-CN.md` is the only translation; the domain profile and the policy schema are published in English only.

## Project status

Early implementation. Version 0.1.0 defines three normative documents — the specification, the policy schema, and the workspace file-system domain profile — and the Windows workspace adapter plus baseline capture are implemented against them.

The first real fixture completes `capture → compare → classify → report` on a non-empty NTFS directory. Rewriting a regular file with different bytes of the same length yields `DIFFERENCES` and a diagnostic `UNKNOWN` under the default policy. See [docs/PROGRESS.md](docs/PROGRESS.md) for the fixture and test results.

Implemented:

- Windows workspace baseline capture (`apriv capture`).
- Manifest construction and validation.
- Canonical JSON (`apriv-canon/0.1`) and SHA-256.
- Root hash over the state projection.
- NTFS directory enumeration through pinned directory handles, with each entry bound to the object that is opened by its 128-bit file identity.
- File content read and hashed on the same verified handle.
- Counting of ignored subtrees through handle enumeration.
- Diagnostic verification via `apriv verify --root ROOT --baseline RECORD`, where `RECORD` is the saved `record.json`. A completed `UNKNOWN` report is written to stdout with exit code `2`. Operational failures use exit code `1` and stderr.

Trusted `PASS` and `DRIFT` and custom policy instances remain outside the implemented path.

Absent by design, outside the current scope (do not read these as pending work):

- USN journal based consistency capture; VSS snapshot capture.
- Signature anchors, key management, external anchoring.
- Permission-domain (DACL/Owner) comparison; ADS content; hard-link semantics.
- Databases, multi-agent coordination.

There are no evaluated results yet. The fixtures in `MANIFEST.md` §12 are not yet wired into a harness, and capture success is not a trust claim: a stored baseline records `trust_status: not_evaluated`. Under the default policy, an honest end-to-end result will be `UNKNOWN` until a trusted integrity reference exists; see `docs/PRINCIPLES.md` §2.

## License

Apache License 2.0. See [LICENSE](LICENSE).
