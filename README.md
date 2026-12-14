# APRIV

**Agent Post-Rollback Integrity Verifier**

> Don't trust the rollback report. Verify the real state.

**[中文版 README](README.zh-CN.md)**

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://www.apache.org/licenses/LICENSE-2.0)

APRIV 0.1.0 is in early implementation. It can capture a Windows/NTFS baseline and compare it with a fresh scan under the built-in default policy. Completed comparisons produce diagnostic `UNKNOWN` reports. [Project status](docs/PROGRESS.md)

---

## Quick start

Run these commands from the repository root in PowerShell 7 on Windows with Python 3.11 and the `py` launcher installed. Use a local NTFS directory with no reparse points in its path for `$Demo`.

```powershell
py -3.11 -m venv .venv
$Python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $Python -m pip install ".[test]"
```

This example captures `payload/state.bin`, changes its contents while keeping it at six bytes, then verifies against the saved baseline.

```powershell
$Demo = Join-Path $env:TEMP ("apriv-demo-" + [Guid]::NewGuid().ToString("N"))
$Root = Join-Path $Demo "workspace"
$Store = Join-Path $Demo "baselines"
New-Item -ItemType Directory -Path (Join-Path $Root "payload") -Force | Out-Null
$File = Join-Path $Root "payload\state.bin"
[IO.File]::WriteAllBytes($File, [Text.Encoding]::UTF8.GetBytes("alpha`n"))

$Capture = & $Python -m apriv capture --root $Root --store $Store `
    --root-id ws-demo --recovery-point-id rp-demo
if ($LASTEXITCODE -ne 0) { throw "capture exited with $LASTEXITCODE" }
$Baseline = $Capture | ConvertFrom-Json

[IO.File]::WriteAllBytes($File, [Text.Encoding]::UTF8.GetBytes("omega`n"))
$Verify = & $Python -m apriv verify --root $Root --baseline $Baseline.record_path
$VerifyExit = $LASTEXITCODE
if ($VerifyExit -ne 2 -or -not $Verify) { throw "verify exited with $VerifyExit without an UNKNOWN report" }
$ReportPath = Join-Path $Demo "verify.json"
$Verify | Set-Content -LiteralPath $ReportPath -Encoding utf8
$ReportPath
```

`capture` requires `--root` (the absolute workspace path), `--store` (outside the workspace), `--root-id` (the workspace identifier), and `--recovery-point-id` (the declared recovery point). Its stdout JSON provides `record_path` and `manifest_path`. Keep `$Store\<baseline-id>\record.json` and `manifest.json` together in their original baseline directory.

`verify` requires `--root` and `--baseline`. Pass the saved `record.json` as `--baseline`. The command writes JSON to stdout, and the example saves it to `$Demo\verify.json` outside the scanned tree. The example yields `DIFFERENCES`, one `CONTENT_CHANGED` discrepancy, and `UNKNOWN` with `diagnostic_only: true`. `MATCH` means the comparison found zero confirmed differences. Check `coverage_gaps` and `result` for what the report can conclude. `verify` validates every generated report against `apriv-report/0.1` before writing stdout; a schema validation failure is an operational error and no report is emitted.

`validate-report` takes a saved report JSON path and checks it against `apriv-report/0.1`. On success stdout is `{"valid":true}`. On schema violations stdout is `{"valid":false,"errors":[...]}`; each element of `errors` is a machine-readable error string with a JSON pointer path where applicable.

| Command | Exit code | Meaning |
|---|---:|---|
| `capture` | `0` | Baseline saved and read back. Its trust status is `not_evaluated`. |
| `validate-report` | `0` | Valid report. Stdout is `{"valid":true}`. |
| `capture`, `verify`, or `validate-report` | `1` | Operational failure. See stderr; stdout is empty. For `validate-report` this includes an unreadable file or invalid JSON input. |
| `verify` | `2` | Stdout contains an `UNKNOWN` report. A blocked comparison has `comparison.outcome: NOT_PERFORMED`. |
| `validate-report` | `2` | Report violates `apriv-report/0.1`. Stdout is `{"valid":false,"errors":[...]}`. |
| CLI argument parsing | `2` | Invalid command or arguments. Usage and the error appear on stderr. |

Use `& $Python -m apriv capture --help`, `& $Python -m apriv verify --help`, and `& $Python -m apriv validate-report --help` for the full option lists and CLI validation contract. The installed `apriv` command also accepts these arguments.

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
| `UNKNOWN` | The available evidence cannot establish either outcome. The report can still contain observed differences. |

`UNKNOWN` is not `PASS`. A system is never declared recovered because verification was incomplete.

## Reproducible results as a project goal

APRIV reports are designed for offline recomputation from fixed inputs. That requires the question itself to be fixed: manifest schema, path encoding and ordering, treatment of empty directories and symbolic links, ignore rules, hash algorithm and canonical serialization, and how a report references a baseline.

Those are defined in [docs/MANIFEST.md](docs/MANIFEST.md) for the first supported domain, a workspace file system.

## Relation to existing tools

Git, ZFS/Btrfs snapshots, AIDE or Tripwire, `rsync --dry-run`, and backup verification systems each address part of this problem: storing history, capturing state, comparing trees, detecting changes, or testing restores.

APRIV is not a file comparison tool. It is an attempt to specify the structured, evidence-based assessment of a recovery claim, including explicit declarations of baseline trust, control and isolation independence, verification scope, and uncertainty. Whether that positioning has practical value is a research question, not a claim in this repository. See [docs/SPEC.md](docs/SPEC.md) §13.

## Documentation

- [docs/SPEC.md](docs/SPEC.md) — specification 0.1.0, normative (English)
- [docs/SPEC.zh-CN.md](docs/SPEC.zh-CN.md) — Chinese translation of the specification, not normative
- [docs/MANIFEST.md](docs/MANIFEST.md) — workspace file-system domain profile: manifest schema, projection and root hash, implicit invariant set, comparison, report schema, conformance vectors
- [docs/POLICY.md](docs/POLICY.md) — `apriv-policy/0.1` and its default policy instance
- [docs/PROGRESS.md](docs/PROGRESS.md) — current development status: what is implemented, what is not, and where work resumes
- [docs/PRINCIPLES.md](docs/PRINCIPLES.md) — development principles and the current MVP scope (governs when other documents conflict)
- [Model/Agent fixture review (independent of the implementer)](docs/reviews/FIRST_FIXTURE_REVIEW.md) — evidence and findings for the first real diagnostic fixture
- [CI implementation report](docs/reviews/CI_IMPLEMENTATION_REPORT.md) — local results and the first GitHub Actions run
- V Gate findings and repairs. [Implementation and regression records](docs/PROGRESS.md#v-gate-实现与验收) — the model/Agent review (independent of the implementer) and review originals are held in the project archive outside this repository
- Documentation consistency. [Repair record](docs/reviews/DOC_REPAIR_2026-12-14.md) — the model/Agent review (independent of the implementer) is held in the project archive

The normative documents are English. `SPEC.zh-CN.md` is the only translation; the domain profile and the policy schema are published in English only.

## Project status

The first real fixture completes `capture → compare → classify → report` on a non-empty NTFS workspace. The model/Agent review (independent of the implementer) covers that fixture and the observed error paths. Its evidence level is Historical archive. [Review findings](docs/reviews/FIRST_FIXTURE_REVIEW.md)

## Evidence status

The project uses three evidence levels in [the progress record](docs/PROGRESS.md). **Current reproducible** means the repository commands and materials can rerun the statement. **Historical archive** means the original record or a copy is available, while the current repository cannot reproduce the historical run by itself. **Unverifiable claim** means only text or metadata is currently available.

The 2026-12-14 historical replay depended on `C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py` and snapshot directories outside the repository. The detailed table records those dependencies. GitHub Actions `Windows CI #1` remains an Unverifiable claim because the cloud log endpoint returned HTTP 403 and the JUnit endpoint returned HTTP 401.

The 2026-12-15 F7 hardening run is Current reproducible. The full suite passed 318 tests with 1 skip, `tests/test_report_schema.py` passed 100, and the same full suite passed 318 with 1 skip in a non-editable installation. The only skip was real symbolic-link creation returning `WinError 1314`. The earlier 2026-12-15 portable-test split run (217 passed, 1 skipped) remains a historical record in the progress file.

For commit `b95d9ab`, both [Windows CI #7](https://github.com/fulingfufu/apriv/actions/runs/49377730933) and [Ubuntu CI #1](https://github.com/fulingfufu/apriv/actions/runs/49377730973) completed with `success`; their run, job and artifact metadata is visible through the public API. Detailed logs return HTTP 403, so the CI test counts are not independently verified here.

Implemented:

- Windows workspace baseline capture (`apriv capture`).
- Manifest construction and validation.
- Canonical JSON (`apriv-canon/0.1`) and SHA-256.
- Root hash over the state projection.
- NTFS directory enumeration through pinned directory handles, with each entry bound to the object that is opened by its 128-bit file identity.
- File content read and hashed on the same verified handle.
- Counting of ignored subtrees through handle enumeration.
- Diagnostic comparison and JSON reports under the built-in default policy.
- Machine-readable `apriv-report/0.1` report schema, production self-validation of generated reports, and the `apriv validate-report` CLI.

Trusted `PASS` and `DRIFT`, custom policy instances, and the full 0.1 conformance suite remain pending. ADS contents and hard-link identity are outside the profile, with category-level disclosures in the report. [Current limits](docs/PROGRESS.md)

Absent by design, outside the current scope (do not read these as pending work):

- USN journal based consistency capture; VSS snapshot capture.
- Signature anchors, key management, external anchoring.
- Permission-domain (DACL/Owner) comparison; ADS content; hard-link semantics.
- Databases, multi-agent coordination.

## Tests and CI

From the repository root, run `.\.venv\Scripts\python.exe -m pytest -q` with the test extra installed. Capture and verification fixtures require Windows and a local NTFS test temporary directory. The portable adapter checks are in `tests/test_fs_adapter_portable.py`. The latest local Windows hardening run passed 318 tests with 1 skip; the skip is real symlink creation returning `WinError 1314`.

This repository has not rerun the suite on a non-Windows host locally in this round. Ubuntu CI #1 for commit `b95d9ab` completed with `success`; detailed test counts are not available through the public API because log downloads return HTTP 403. The Windows CI workflow runs the same suite on `windows-2025` with Python 3.11 x64 and retains JUnit XML. [Windows CI runs](https://github.com/fulingfufu/apriv/actions/workflows/windows-ci.yml)

The Ubuntu CI workflow runs on `ubuntu-latest` with Python 3.11 x64, installs the test extra (`pip install ".[test]"`), runs the full pytest suite, and retains JUnit XML. For commit `b95d9ab`, Ubuntu CI #1 completed with `success`; detailed logs and test counts require GitHub sign-in. [Ubuntu CI run](https://github.com/fulingfufu/apriv/actions/runs/49377730973)

GitHub requires sign-in for detailed logs and artifact downloads.

## License

Apache License 2.0. See [LICENSE](LICENSE).
