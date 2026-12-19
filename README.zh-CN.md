# APRIV
**Agent 回滚后完整性验证器**

> 不要相信回滚报告，要验证真实状态。

**[English README](README.md)**

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://www.apache.org/licenses/LICENSE-2.0)

APRIV 0.1.0 处于早期实现阶段。它能在 Windows/NTFS 上采集基线，并用内置默认 Policy 比较当前工作区，生成诊断性 `UNKNOWN` 报告；`verify --policy FILE` 可加载自定义 Policy，显式宽松 Policy 可产出 `DRIFT`，放弃独立性 substantiation 的 Policy 可产出 `PASS`。 [项目状态](docs/PROGRESS.md)

---
## 快速开始
在已安装 Python 3.11 和 `py` 启动器的 Windows 上，从仓库根目录用 PowerShell 7 执行。`$Demo` 请放在本地 NTFS 卷上，路径及其祖先目录不应包含重解析点。

```powershell
py -3.11 -m venv .venv
$Python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $Python -m pip install ".[test]"
```

示例先采集 `payload/state.bin`，再改写文件内容。改写前后均为 6 字节，验证使用已保存的基线。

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

`capture` 必填 `--root`（工作区绝对路径）、`--store`（工作区外的绝对本地盘路径；相对路径、UNC/远程路径、重解析点路径会被拒绝）、`--root-id`（工作区标识）和 `--recovery-point-id`（声明的恢复点标识）。stdout 的 JSON 提供 `record_path` 和 `manifest_path`。请将 `$Store\<baseline-id>\record.json` 和 `manifest.json` 保存在原基线目录内。

`verify` 必填 `--root` 和 `--baseline`，后者指向已保存的 `record.json`。命令向 stdout 写 JSON，示例将它保存到工作区外的 `$Demo\verify.json`。预期报告为 `DIFFERENCES`、一条 `CONTENT_CHANGED` 和诊断性 `UNKNOWN`，并带有 `diagnostic_only: true`。`MATCH` 表示比较未发现可确认差异，覆盖情况和最终判定分别查看 `coverage_gaps` 与 `result`。`verify` 在写 stdout 前用 `apriv-report/0.1` 校验每份生成的报告；校验失败按操作错误处理，不输出报告。

`validate-report` 接收已保存报告的 JSON 路径并按 `apriv-report/0.1` 校验。合法时 stdout 为 `{"valid":true}`；schema 违规时 stdout 为 `{"valid":false,"errors":[...]}`，`errors` 的每个元素是机器可读错误字符串，适用时包含 JSON pointer 路径。

| 命令 | 退出码 | 含义 |
|---|---:|---|
| `capture` | `0` | 基线保存并读回成功，信任状态为 `not_evaluated`。 |
| `validate-report` | `0` | 报告合法。stdout 为 `{"valid":true}`。 |
| `capture`、`verify` 或 `validate-report` | `1` | 整体操作失败。错误写入 stderr，stdout 为空；`validate-report` 的文件不可读或非合法 JSON 输入也走此出口。 |
| `verify` | `0` | stdout 已输出 `PASS` 报告（例如在未改动的工作区使用 `--policy examples/policies/local-pass.json`）。 |
| `verify` | `2` | stdout 已输出 `UNKNOWN` 报告。比较前置条件失败时，`comparison.outcome` 为 `NOT_PERFORMED`。 |
| `verify` | `3` | stdout 已输出 `DRIFT` 报告。 |
| `validate-report` | `2` | 报告违反 `apriv-report/0.1`。stdout 为 `{"valid":false,"errors":[...]}`。 |
| CLI 参数解析 | `2` | 命令或参数无效，用法和错误写入 stderr。 |

完整参数和 CLI 校验契约可通过 `& $Python -m apriv capture --help`、`& $Python -m apriv verify --help` 与 `& $Python -m apriv validate-report --help` 查看。安装后的 `apriv` 命令也接受同样的参数。
### 用宽松 Policy 获得 DRIFT

`examples/policies/local-drift.json` 是一个刻意弱化的 Policy 实例：设置 `policy_id: "local-drift"`、`required_baseline_dimensions: []`、`require_protected_integrity_reference: false`、`allow_unsigned_baseline: true`、`require_recovery_point: false`、`author.kind: "user"` 和 `author_relation: "host_of_evaluated"`，其余字段保持 `apriv-default` 的值。它更弱是因为移除了上述基线信任要求；它仍无法产生 `PASS`：控制与隔离两轴以及静止性仍未确立。复用上文示例中的 `$Python`、`$Root` 和 `$Baseline`，并保持 `payload/state.bin` 已被改写为 `omega\n`：

```powershell
$Policy = Join-Path (Get-Location) "examples\policies\local-drift.json"
$Drift = & $Python -m apriv verify --root $Root --baseline $Baseline.record_path --policy $Policy
$DriftExit = $LASTEXITCODE
if ($DriftExit -ne 3 -or -not $Drift) { throw "verify exited with $DriftExit without a DRIFT report" }
$DriftReport = $Drift | ConvertFrom-Json
$DriftReport | Select-Object result, result_reasons, diagnostic_only, @{n='policy_id';e={$_.policy.policy_id}}, @{n='policy_limitations';e={$_.policy.limitations}}
```

报告的 `policy.limitations` 会写明来源文件，披露该 policy 文件位于评估方可写路径且可能在定义与使用之间被修改，并按字段名字节序逐项列出所有放宽：`relaxed: allow_unsigned_baseline false→true`、`relaxed: require_protected_integrity_reference true→false`、`relaxed: require_recovery_point true→false`、`relaxed: required_baseline_dimensions [provenance,capture_context,integrity,completeness,relevance]→[]`。损坏的 policy JSON 退出 `1`；合法 JSON 但违反 POLICY §3 的 policy 产生带 `invalid_policy` 的 `UNKNOWN`。

### Git 工作区

对 Git 工作区执行 capture 时应加 `--ignore ".git/"`（末尾 `/` 在 `glob-v1` 下排除该目录及其所有后代；见 [docs/MANIFEST.md](docs/MANIFEST.md) 第 7 节）。否则普通 Git 操作会改动 `.git` 内部文件，在 `.git` 内产生大量 discrepancy：2026-12-17 现场试验（场景 B，`F:\APRIV-archive\field-trial-20261217.md`）中，一次空的 `git commit` 产生 502 条 discrepancy，全部位于 `.git` 内，报告无法用于判断工作区回滚是否干净。完整示例命令：

```powershell
$Policy = Join-Path (Get-Location) "examples\policies\local-drift.json"
$Capture = & $Python -m apriv capture --root $Root --store $Store `
    --root-id ws-demo --recovery-point-id rp-demo --ignore ".git/"
if ($LASTEXITCODE -ne 0) { throw "capture exited with $LASTEXITCODE" }
$Baseline = $Capture | ConvertFrom-Json
$Verify = & $Python -m apriv verify --root $Root --baseline $Baseline.record_path --policy $Policy
```

`git checkout -- .` 会恢复已跟踪文件的修改和删除，但不会清理未跟踪文件、留在磁盘上的重命名目标和空目录；这些会在报告中以 `RESIDUAL` discrepancy 出现。需要彻底回滚时应使用 `git clean -fd` 清理它们。

### 自己用：用 local-pass 得到 PASS

`examples/policies/local-pass.json` 是一个 `apriv-policy/0.2` 实例，设置 `require_substantiated_independence: false`、`required_baseline_dimensions: []`、`require_quiescent: false`、`min_control_level: C0`、`min_isolation_level: I0`，其余放宽项见其 `policy.limitations`。它是自我评估 Policy，不构成第三方保证；报告仍把控制与隔离两条轴记为 `UNKNOWN`。

在未改动的工作区上（对快速开始示例，将 `payload/state.bin` 恢复为 `alpha\n` 或重新采集基线），以下命令产出 `PASS`、退出码 `0`，且 `result_reasons` 为空：

```powershell
$Policy = Join-Path (Get-Location) "examples\policies\local-pass.json"
$Pass = & $Python -m apriv verify --root $Root --baseline $Baseline.record_path --policy $Policy
$PassExit = $LASTEXITCODE
if ($PassExit -ne 0 -or -not $Pass) { throw "verify exited with $PassExit without a PASS report" }
$PassReport = $Pass | ConvertFrom-Json
$PassReport | Select-Object result, result_reasons, result_reason, diagnostic_only, @{n='policy_id';e={$_.policy.policy_id}}, @{n='policy_limitations';e={$_.policy.limitations}}
```

预期：`result=PASS`、`result_reasons=[]`、`result_reason=null`、`diagnostic_only=false`、退出码 `0`。修改 `payload/state.bin`（例如改为 `omega\n`）后，同一命令产出 `DRIFT`、退出码 `3`、`result_reasons=[]`。任何覆盖缺口仍会阻止 `PASS` 并产生 `UNKNOWN`。

## 问题背景
AI Agent 在执行任务时会修改文件、数据库、配置和外部资源。当 Agent 出错时，回滚机制可能尝试把系统恢复到较早的状态。

但报告成功的回滚并不等于所有内容都已恢复：修改可能残留，资源可能只被部分恢复，不同资源之间的恢复结果可能不一致，有些情况下结果根本无法判断。

因此验证不能是去读回滚机制自己的成功报告。验证必须独立于它所评估的组件，并且必须说明自己不知道什么。
## APRIV 做什么
APRIV 依据经过验证的恢复基线，将实际观测到的回滚后状态与一组声明过的恢复不变量进行比对。它不执行回滚、不修复状态，也不替代恢复机制。

原则：

- **只读** —— 验证不修改被验证的状态。
- **基于证据** —— 每个结论都有可追溯的证据支持。
- **失败关闭** —— 证据不足、相互冲突或过期时，绝不视为成功。
- **明确范围** —— 每个结论都说明自己检查了什么、没检查什么。
- **可验证的主张** —— 已检查的属性、假设的属性和无法建立的属性，三者必须分开表达。

## 独立性有两条轴
独立性不是单一属性。每次验证必须分别声明两条轴的级别。

控制独立性 —— 由谁决定验证是否执行、何时执行、持续多久：

| 级别 | 含义 |
|---|---|
| C0 | 由被评估的 Agent 或回滚组件自我报告 |
| C1 | 由 Agent 调用；Agent 可以跳过或中途放弃 |
| C2 | 由 Agent Host 通过生命周期钩子协调 |
| C3 | 由被评估执行权限之外的方触发并管理 |

隔离域独立性 —— 验证器与证据相对于被评估系统位于何处：

| 级别 | 含义 |
|---|---|
| I0 | 同进程或同权限域 |
| I1 | 独立进程或账户，共享主机与内核 |
| I2 | 独立主机或安全域，受保护存储或外部锚定 |

两条轴互不蕴含。C3 配 I1，仍挡不住主机级对手；I2 配 C1，仍是一个 Agent 可以跳过的验证。不存在合并标签，早期使用的单轴「L0–L3」已撤回。
## 验证结果

| 结果 | 含义 |
|---|---|
| `PASS` | 声明范围已检查完毕，必要不变量全部满足，证据与策略要求均达标 |
| `DRIFT` | 有效证据确认了与声明恢复要求之间的差异 |
| `UNKNOWN` | 现有证据不足以确定上述任一结果。报告仍可列出观察到的差异。 |

`UNKNOWN` 不等于 `PASS`。绝不因为验证不完整就宣称系统已经恢复。
## 以固定输入复算结果的项目目标
APRIV 的报告设计为可根据固定输入离线复算。这要求问题本身被钉死：Manifest Schema、路径编码与排序、空目录与符号链接的处理、忽略规则、哈希算法与规范化序列化，以及报告如何引用基线。

这些东西在 [docs/MANIFEST.md](docs/MANIFEST.md) 中针对第一个受支持的状态域（工作区文件系统）做了定义。
## 与现有工具的关系
Git、ZFS/Btrfs 快照、AIDE 或 Tripwire、`rsync --dry-run`、备份恢复验证系统，各自解决了这个问题的一部分：存历史、抓状态、比目录树、查改动、测恢复。

APRIV 不是文件比较工具。它试图规定的是：对外部提出的一个恢复声明，做结构化、基于证据的评估，并显式声明基线可信度、控制与隔离独立性、验证范围和不确定性。这个定位是否有实用价值属于研究问题，不是本仓库的主张。见 [docs/SPEC.md](docs/SPEC.md) 第 13 节。
## 项目文档
- [docs/SPEC.md](docs/SPEC.md) —— 0.1.0 规格，规范版本（英文）
- [docs/SPEC.zh-CN.md](docs/SPEC.zh-CN.md) —— 规格的中文译本，非规范版本
- [docs/MANIFEST.md](docs/MANIFEST.md) —— 工作区文件系统域规定：清单 Schema、投影与根哈希、隐式不变量集合、比对、报告 Schema、一致性向量
- [docs/POLICY.md](docs/POLICY.md) —— `apriv-policy/0.1`/`0.2` 和默认 Policy 实例
- [docs/PROGRESS.md](docs/PROGRESS.md) —— 当前开发进度：已实现什么、未实现什么、下次从哪里接着做
- [docs/PRINCIPLES.md](docs/PRINCIPLES.md) —— 开发原则与当前 MVP 范围（与其他文档冲突时以它为准）
- 历史审查记录见 [docs/reviews/](docs/reviews/)

规范文档以英文为准。只有规格提供了中文译本；域规定与策略 Schema 仅以英文发布。
## 项目状态
APRIV 0.1.0 处于早期 MVP 实现阶段：真实 NTFS 工作区可完成 `capture → compare → classify → report`。内置默认 Policy 产出诊断性 `UNKNOWN` 报告；`verify --policy FILE` 可加载自定义 Policy，显式宽松 Policy 可产出 `DRIFT`（退出码 3），`examples/policies/local-pass.json` 在放弃独立性 substantiation 时可在未改动工作区产出 `PASS`（退出码 0）。
完整一致性验证、独立审查与正式验收仍待完成；`PASS` 所需的保证水平由所引用的 Policy 选择。详见 [docs/PROGRESS.md](docs/PROGRESS.md)。
## 测试与 CI
安装测试依赖（`pip install ".[test]"`）后，从仓库根目录运行 `.\.venv\Scripts\python.exe -m pytest -q`；采集与验证用例要求 Windows 及本地 NTFS 测试临时目录。
[Windows CI](https://github.com/fulingfufu/apriv/actions/workflows/windows-ci.yml) · [Ubuntu CI](https://github.com/fulingfufu/apriv/actions/workflows/ubuntu-ci.yml)
## 许可证
Apache License 2.0。详情见 [LICENSE](LICENSE)。
