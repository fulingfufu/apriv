# APRIV

**Agent 回滚后完整性验证器**

> 不要相信回滚报告，要验证真实状态。

**[English README](README.md)**

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://www.apache.org/licenses/LICENSE-2.0)

APRIV 0.1.0 处于早期实现阶段。它能在 Windows/NTFS 上采集基线，再用内置默认 Policy 比较当前工作区。完成比较后生成诊断性 `UNKNOWN` 报告。 [项目状态](docs/PROGRESS.md)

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

`capture` 必填 `--root`（工作区绝对路径）、`--store`（工作区外的存储目录）、`--root-id`（工作区标识）和 `--recovery-point-id`（声明的恢复点标识）。stdout 的 JSON 提供 `record_path` 和 `manifest_path`。请将 `$Store\<baseline-id>\record.json` 和 `manifest.json` 保存在原基线目录内。

`verify` 必填 `--root` 和 `--baseline`，后者指向已保存的 `record.json`。命令向 stdout 写 JSON，示例将它保存到工作区外的 `$Demo\verify.json`。预期报告为 `DIFFERENCES`、一条 `CONTENT_CHANGED` 和诊断性 `UNKNOWN`，并带有 `diagnostic_only: true`。`MATCH` 表示比较未发现可确认差异，覆盖情况和最终判定分别查看 `coverage_gaps` 与 `result`。`verify` 在写 stdout 前用 `apriv-report/0.1` 校验每份生成的报告；校验失败按操作错误处理，不输出报告。

`validate-report` 接收已保存报告的 JSON 路径并按 `apriv-report/0.1` 校验。合法时 stdout 为 `{"valid":true}`；schema 违规时 stdout 为 `{"valid":false,"errors":[...]}`，`errors` 的每个元素是机器可读错误字符串，适用时包含 JSON pointer 路径。

| 命令 | 退出码 | 含义 |
|---|---:|---|
| `capture` | `0` | 基线保存并读回成功，信任状态为 `not_evaluated`。 |
| `validate-report` | `0` | 报告合法。stdout 为 `{"valid":true}`。 |
| `capture`、`verify` 或 `validate-report` | `1` | 整体操作失败。错误写入 stderr，stdout 为空；`validate-report` 的文件不可读或非合法 JSON 输入也走此出口。 |
| `verify` | `2` | stdout 已输出 `UNKNOWN` 报告。比较前置条件失败时，`comparison.outcome` 为 `NOT_PERFORMED`。 |
| `validate-report` | `2` | 报告违反 `apriv-report/0.1`。stdout 为 `{"valid":false,"errors":[...]}`。 |
| CLI 参数解析 | `2` | 命令或参数无效，用法和错误写入 stderr。 |

完整参数和 CLI 校验契约可通过 `& $Python -m apriv capture --help`、`& $Python -m apriv verify --help` 与 `& $Python -m apriv validate-report --help` 查看。安装后的 `apriv` 命令也接受同样的参数。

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
- [docs/POLICY.md](docs/POLICY.md) —— `apriv-policy/0.1` 和默认 Policy 实例
- [docs/PROGRESS.md](docs/PROGRESS.md) —— 当前开发进度：已实现什么、未实现什么、下次从哪里接着做
- [docs/PRINCIPLES.md](docs/PRINCIPLES.md) —— 开发原则与当前 MVP 范围（与其他文档冲突时以它为准）
- [首个 fixture 模型/Agent 审查（独立于实现者）](docs/reviews/FIRST_FIXTURE_REVIEW.md) —— 首个真实诊断闭环的证据与结论
- [CI 实施报告](docs/reviews/CI_IMPLEMENTATION_REPORT.md) —— 本地验证与首轮 GitHub Actions 运行
- V Gate 审查发现与修复。 [实现与回归记录](docs/PROGRESS.md#v-gate-实现与验收)；模型/Agent 审查（独立于实现者）与审查原文存于项目外部档案，不在仓库内
- 文档一致性。 [修复记录](docs/reviews/DOC_REPAIR_2026-12-14.md)；模型/Agent 审查（独立于实现者）原文存于项目外部档案

规范文档以英文为准。只有规格提供了中文译本；域规定与策略 Schema 仅以英文发布。

## 项目状态

首个真实 fixture 在非空 NTFS 工作区完成 `capture → compare → classify → report`。模型/Agent 审查（独立于实现者）覆盖该 fixture 及实测的错误路径，证据等级为历史存档。 [审查结论](docs/reviews/FIRST_FIXTURE_REVIEW.md)

## 证据状态

项目在[进度记录](docs/PROGRESS.md)中使用三档证据等级。**当前可复算**表示按仓库内命令和材料即可重跑；**历史存档**表示原始记录或副本可取得，但当前仓库不能独立复算历史运行；**不可核验声明**表示当前只有文字或元数据。

2026-12-14 的历史复跑依赖仓库外的 `C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py` 及快照目录，详细表格记录了这些依赖。GitHub Actions `Windows CI #1` 保持为不可核验声明，因为云端日志接口返回 HTTP 403，JUnit 接口返回 HTTP 401。

2026-12-15 F7 加固实跑属于当前可复算。全量 318 项通过、1 项跳过，`tests/test_report_schema.py` 100 项通过；非 editable 安装中全量同为 318 项通过、1 项跳过。唯一跳过来自真实符号链接创建返回 `WinError 1314`。更早的 2026-12-15 拆分可移植测试后的 217 项通过 / 1 项跳过记录留在进度文件中作为历史记录。

提交 `b95d9ab` 的 [Windows CI #7](https://github.com/fulingfufu/apriv/actions/runs/49377730933) 与 [Ubuntu CI #1](https://github.com/fulingfufu/apriv/actions/runs/49377730973) 均为 `success`；公开 API 可见运行、步骤与产物元数据。详细日志返回 HTTP 403，因此 CI 的测试计数未在本次更新中独立复核。

已实现：

- Windows 工作区基线采集（`apriv capture`）。
- Manifest 构建与校验。
- 规范化 JSON（`apriv-canon/0.1`）与 SHA-256。
- 面向状态投影的 Root Hash。
- 通过钉住的目录句柄枚举 NTFS 目录，每个条目按 128 位文件身份与真正打开的对象绑定。
- 在同一已验证句柄上读取文件内容并计算哈希。
- 通过句柄枚举统计被忽略子树的数量。
- 内置默认 Policy 下的诊断比较与 JSON 报告。
- `apriv-report/0.1` 机器可读报告 schema、生成报告的生产路径自校验，以及 `apriv validate-report` CLI。

可信 `PASS`、`DRIFT`、自定义 Policy 实例和全套 0.1 一致性验证仍待完成。ADS 内容和硬链接身份属于域外，报告按类别披露。 [当前限制](docs/PROGRESS.md)

**当前范围之外、本就不存在（不要读成待办工作）**：

- 基于 USN 日志的一致性采集；VSS 快照采集。
- 签名锚点、密钥管理、外部锚定。
- 权限域（DACL/Owner）比较；ADS 内容；硬链接语义。
- 数据库、多 Agent 协作。

## 测试与 CI

安装项目的测试依赖后，从仓库根目录运行 `.\.venv\Scripts\python.exe -m pytest -q`。采集与验证用例要求 Windows 及本地 NTFS 测试临时目录。可移植的适配器检查位于 `tests/test_fs_adapter_portable.py`。本轮 Windows 本机加固实跑为 318 项通过、1 项跳过；跳过的是真实符号链接创建返回 `WinError 1314`。

本轮未在本机非 Windows 主机复跑测试套件。提交 `b95d9ab` 的 Ubuntu CI #1 为 `success`；由于日志下载返回 HTTP 403，公开 API 不提供测试计数。Windows CI 工作流在 `windows-2025` 和 Python 3.11 x64 上运行相同测试套件，并保留 JUnit XML。 [Windows CI 运行记录](https://github.com/fulingfufu/apriv/actions/workflows/windows-ci.yml)

Ubuntu CI 工作流在 `ubuntu-latest` 和 Python 3.11 x64 上执行 `pip install ".[test]"`、全量 pytest，并保留 JUnit XML。提交 `b95d9ab` 的 Ubuntu CI #1 为 `success`；详细日志和测试计数需要登录 GitHub。 [Ubuntu CI 运行](https://github.com/fulingfufu/apriv/actions/runs/49377730973)

GitHub 的详细日志与产物下载需要登录。

## 许可证

Apache License 2.0。详情见 [LICENSE](LICENSE)。
