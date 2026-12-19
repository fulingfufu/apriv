# APRIV
**Agent Post-Rollback Integrity Verifier**

> Don't trust the rollback report. Verify the real state.

**[中文版 README](README.zh-CN.md)**

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://www.apache.org/licenses/LICENSE-2.0)

APRIV 0.1.0 is in early implementation. It can capture a Windows/NTFS baseline and compare it with a fresh scan under the built-in default policy, producing diagnostic `UNKNOWN` reports; `verify --policy FILE` can load a custom policy, an explicitly relaxed policy can produce `DRIFT`, and a policy that waives independence substantiation can produce `PASS`. [Project status](docs/PROGRESS.md)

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

`capture` requires `--root` (the absolute workspace path), `--store` (an absolute local drive path outside the workspace; relative paths, UNC/remote paths, and paths containing reparse points are rejected), `--root-id` (the workspace identifier), and `--recovery-point-id` (the declared recovery point). Its stdout JSON provides `record_path` and `manifest_path`. Keep `$Store\<baseline-id>\record.json` and `manifest.json` together in their original baseline directory.

`verify` requires `--root` and `--baseline`. Pass the saved `record.json` as `--baseline`. The command writes JSON to stdout, and the example saves it to `$Demo\verify.json` outside the scanned tree. The example yields `DIFFERENCES`, one `CONTENT_CHANGED` discrepancy, and `UNKNOWN` with `diagnostic_only: true`. `MATCH` means the comparison found zero confirmed differences. Check `coverage_gaps` and `result` for what the report can conclude. `verify` validates every generated report against `apriv-report/0.1` before writing stdout; a schema validation failure is an operational error and no report is emitted.

`validate-report` takes a saved report JSON path and checks it against `apriv-report/0.1`. On success stdout is `{"valid":true}`. On schema violations stdout is `{"valid":false,"errors":[...]}`; each element of `errors` is a machine-readable error string with a JSON pointer path where applicable.

| Command | Exit code | Meaning |
|---|---:|---|
| `capture` | `0` | Baseline saved and read back. Its trust status is `not_evaluated`. |
| `validate-report` | `0` | Valid report. Stdout is `{"valid":true}`. |
| `capture`, `verify`, or `validate-report` | `1` | Operational failure. See stderr; stdout is empty. For `validate-report` this includes an unreadable file or invalid JSON input. |
| `verify` | `0` | Stdout contains a `PASS` report (for example with `--policy examples/policies/local-pass.json` on an unchanged workspace). |
| `verify` | `2` | Stdout contains an `UNKNOWN` report. A blocked comparison has `comparison.outcome: NOT_PERFORMED`. |
| `verify` | `3` | Stdout contains a `DRIFT` report. |
| `validate-report` | `2` | Report violates `apriv-report/0.1`. Stdout is `{"valid":false,"errors":[...]}`. |
| CLI argument parsing | `2` | Invalid command or arguments. Usage and the error appear on stderr. |

Use `& $Python -m apriv capture --help`, `& $Python -m apriv verify --help`, and `& $Python -m apriv validate-report --help` for the full option lists and CLI validation contract. The installed `apriv` command also accepts these arguments.
### Getting DRIFT with a relaxed Policy

`examples/policies/local-drift.json` is a deliberately weaker policy instance: it sets `policy_id: "local-drift"`, `required_baseline_dimensions: []`, `require_protected_integrity_reference: false`, `allow_unsigned_baseline: true`, `require_recovery_point: false`, `author.kind: "user"`, and `author_relation: "host_of_evaluated"`; all other fields keep the `apriv-default` values. It is weaker because it removes those baseline trust requirements, but it still cannot yield `PASS`: the control and isolation axes and quiescence remain unsubstantiated. Reusing `$Python`, `$Root`, and `$Baseline` from the example above, with `payload/state.bin` changed to `omega\n`:

```powershell
$Policy = Join-Path (Get-Location) "examples\policies\local-drift.json"
$Drift = & $Python -m apriv verify --root $Root --baseline $Baseline.record_path --policy $Policy
$DriftExit = $LASTEXITCODE
if ($DriftExit -ne 3 -or -not $Drift) { throw "verify exited with $DriftExit without a DRIFT report" }
$DriftReport = $Drift | ConvertFrom-Json
$DriftReport | Select-Object result, result_reasons, diagnostic_only, @{n='policy_id';e={$_.policy.policy_id}}, @{n='policy_limitations';e={$_.policy.limitations}}
```

The report's `policy.limitations` names the source file, discloses that the policy file is writable by the evaluated party and could have been changed between definition and use, and lists every relaxation in byte order of the field name: `relaxed: allow_unsigned_baseline false→true`, `relaxed: require_protected_integrity_reference true→false`, `relaxed: require_recovery_point true→false`, and `relaxed: required_baseline_dimensions [provenance,capture_context,integrity,completeness,relevance]→[]`. A malformed policy JSON exits `1`; a valid JSON policy that violates POLICY §3 yields `UNKNOWN` with `invalid_policy`.

### Git workspaces

For a Git workspace, capture with `--ignore ".git/"` (a trailing `/` excludes that directory and all descendants under `glob-v1`; see [docs/MANIFEST.md](docs/MANIFEST.md) §7). Otherwise ordinary Git activity changes internal `.git` files and produces many discrepancies inside `.git`: in the 2026-12-17 field trial (scenario B, `F:\APRIV-archive\field-trial-20261217.md`), one empty `git commit` produced 502 discrepancies, all inside `.git`, making the report unusable for judging workspace rollback. Complete example:

```powershell
$Policy = Join-Path (Get-Location) "examples\policies\local-drift.json"
$Capture = & $Python -m apriv capture --root $Root --store $Store `
    --root-id ws-demo --recovery-point-id rp-demo --ignore ".git/"
if ($LASTEXITCODE -ne 0) { throw "capture exited with $LASTEXITCODE" }
$Baseline = $Capture | ConvertFrom-Json
$Verify = & $Python -m apriv verify --root $Root --baseline $Baseline.record_path --policy $Policy
```

`git checkout -- .` restores tracked modifications and deletions but does not remove untracked files, a rename target left on disk, or empty directories; these appear as `RESIDUAL` discrepancies in the report. Use `git clean -fd` to remove them for a complete rollback.

### For yourself: getting PASS with local-pass

`examples/policies/local-pass.json` is an `apriv-policy/0.2` instance with `require_substantiated_independence: false`, `required_baseline_dimensions: []`, `require_quiescent: false`, `min_control_level: C0`, `min_isolation_level: I0`, and the other explicit relaxations shown by its `policy.limitations`. It is a self-assessment policy, not third-party assurance; the report still records both independence axes as `UNKNOWN`.

On an unchanged workspace (for the quick-start example, restore `payload/state.bin` to `alpha\n` or capture a fresh baseline), this command yields `PASS` with exit code `0` and empty `result_reasons`:

```powershell
$Policy = Join-Path (Get-Location) "examples\policies\local-pass.json"
$Pass = & $Python -m apriv verify --root $Root --baseline $Baseline.record_path --policy $Policy
$PassExit = $LASTEXITCODE
if ($PassExit -ne 0 -or -not $Pass) { throw "verify exited with $PassExit without a PASS report" }
$PassReport = $Pass | ConvertFrom-Json
$PassReport | Select-Object result, result_reasons, result_reason, diagnostic_only, @{n='policy_id';e={$_.policy.policy_id}}, @{n='policy_limitations';e={$_.policy.limitations}}
```

Expected: `result=PASS`, `result_reasons=[]`, `result_reason=null`, `diagnostic_only=false`, exit `0`. After changing `payload/state.bin` (for example to `omega\n`), the same command yields `DRIFT` with exit code `3` and `result_reasons=[]`. Any coverage gap still blocks `PASS` and yields `UNKNOWN`.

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
- [docs/POLICY.md](docs/POLICY.md) — `apriv-policy/0.1`/`0.2` and the default policy instance
- [docs/PROGRESS.md](docs/PROGRESS.md) — current development status: what is implemented, what is not, and where work resumes
- [docs/PRINCIPLES.md](docs/PRINCIPLES.md) — development principles and the current MVP scope (governs when other documents conflict)
- Historical review records are in [docs/reviews/](docs/reviews/)

The normative documents are English. `SPEC.zh-CN.md` is the only translation; the domain profile and the policy schema are published in English only.
## Project status
APRIV 0.1.0 is in early MVP implementation: `capture → compare → classify → report` works on a real NTFS workspace. The built-in default Policy produces diagnostic `UNKNOWN` reports; `verify --policy FILE` loads a custom Policy, explicitly relaxed Policy instances can produce `DRIFT` (exit code 3), and `examples/policies/local-pass.json` can produce `PASS` (exit code 0) when the policy waives independence substantiation.
The full conformance suite, independent review, and formal acceptance remain pending; the assurance required for `PASS` is selected by the cited Policy. See [docs/PROGRESS.md](docs/PROGRESS.md).
## Tests and CI
Install the test extra (`pip install ".[test]"`) and run `.\.venv\Scripts\python.exe -m pytest -q` from the repository root; capture and verification fixtures require Windows and a local NTFS temporary directory.
[Windows CI](https://github.com/fulingfufu/apriv/actions/workflows/windows-ci.yml) · [Ubuntu CI](https://github.com/fulingfufu/apriv/actions/workflows/ubuntu-ci.yml)
## License
Apache License 2.0. See [LICENSE](LICENSE).
