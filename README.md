# APRIV

**Agent Post-Rollback Integrity Verifier**

> Don't trust the rollback report. Verify the real state.

**Status: specification only.** This repository currently contains documents, not an implementation. Nothing here claims working software.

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

The normative documents are English. `SPEC.zh-CN.md` is the only translation; the domain profile and the policy schema are published in English only.

## Project status

Specification and research stage. Version 0.1.0 consists of three normative documents: the specification, the policy schema, and the workspace file-system domain profile. The repository does not yet contain an implementation or evaluated results; the next step is a reference implementation that runs the fixtures in `MANIFEST.md` §12.

## License

GNU General Public License v3.0. See [LICENSE](LICENSE).

---

# APRIV

**Agent 回滚后完整性验证器**

> 不要相信回滚报告，要验证真实状态。

**状态：仅有规格。** 本仓库当前只有文档，没有实现。这里不声称任何可运行的软件。

---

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
| `UNKNOWN` | 现有证据无法确立任何一种结果 |

`UNKNOWN` 不等于 `PASS`。绝不因为验证不完整就宣称系统已经恢复。

## 一个第三方可以复算的结果

APRIV 的报告意在让一个既不信任 Agent 也不信任回滚机制的人离线复现。这要求问题本身被钉死：Manifest Schema、路径编码与排序、空目录与符号链接的处理、忽略规则、哈希算法与规范化序列化，以及报告如何引用基线。

这些东西在 [docs/MANIFEST.md](docs/MANIFEST.md) 中针对第一个受支持的状态域（工作区文件系统）做了定义。

## 与现有工具的关系

Git、ZFS/Btrfs 快照、AIDE 或 Tripwire、`rsync --dry-run`、备份恢复验证系统，各自解决了这个问题的一部分：存历史、抓状态、比目录树、查改动、测恢复。

APRIV 不是文件比较工具。它试图规定的是：对外部提出的一个恢复声明，做结构化、基于证据的评估，并显式声明基线可信度、控制与隔离独立性、验证范围和不确定性。这个定位是否有实用价值属于研究问题，不是本仓库的主张。见 [docs/SPEC.md](docs/SPEC.md) 第 13 节。

## 项目文档

- [docs/SPEC.md](docs/SPEC.md) —— 0.1.0 规格，规范版本（英文）
- [docs/SPEC.zh-CN.md](docs/SPEC.zh-CN.md) —— 规格的中文译本，非规范版本
- [docs/MANIFEST.md](docs/MANIFEST.md) —— 工作区文件系统域规定：清单 Schema、投影与根哈希、隐式不变量集合、比对、报告 Schema、一致性向量
- [docs/POLICY.md](docs/POLICY.md) —— `policy/0.1`：每次 PASS 所依据的接受门槛

规范文档以英文为准。只有规格提供了中文译本；域规定与策略 Schema 仅以英文发布。

## 项目状态

规格设计与研究阶段。0.1.0 由三份规范文档组成：规格、策略 Schema、工作区文件系统域规定。本仓库尚无实现，也没有评估结果；下一步是写出参考实现，跑通 `MANIFEST.md` 第 12 节的 fixture。

## 许可证

GNU General Public License v3.0。详情见 [LICENSE](LICENSE)。
