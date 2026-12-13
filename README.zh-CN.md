# APRIV

**Agent 回滚后完整性验证器**

> 不要相信回滚报告，要验证真实状态。

**[English README](README.md)**

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://www.apache.org/licenses/LICENSE-2.0)

**状态：早期实现阶段。** Windows 基线采集和首个诊断验证 fixture 已跑通。USN、VSS、签名锚点、外部锚定、数据库、多 Agent 协作**在本仓库中不存在**。当前范围与开发原则见 [docs/PRINCIPLES.md](docs/PRINCIPLES.md)。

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
- [docs/PROGRESS.md](docs/PROGRESS.md) —— 当前开发进度：已实现什么、未实现什么、下次从哪里接着做
- [docs/PRINCIPLES.md](docs/PRINCIPLES.md) —— 开发原则与当前 MVP 范围（与其他文档冲突时以它为准）

规范文档以英文为准。只有规格提供了中文译本；域规定与策略 Schema 仅以英文发布。

## 项目状态

早期实现阶段。0.1.0 定义了三份规范文档——规格、策略 Schema、工作区文件系统域规定——Windows 工作区适配器与基线采集已按这些规范实现。

首个真实 fixture 在非空 NTFS 目录上完成 `capture → compare → classify → report`。普通文件同尺寸改写后，比较给出 `DIFFERENCES`，默认 Policy 给出诊断性 `UNKNOWN`。Fixture 与实测结果见 [docs/PROGRESS.md](docs/PROGRESS.md)。

已实现：

- Windows 工作区基线采集（`apriv capture`）。
- Manifest 构建与校验。
- 规范化 JSON（`apriv-canon/0.1`）与 SHA-256。
- 面向状态投影的 Root Hash。
- 通过钉住的目录句柄枚举 NTFS 目录，每个条目按 128 位文件身份与真正打开的对象绑定。
- 在同一已验证句柄上读取文件内容并计算哈希。
- 通过句柄枚举统计被忽略子树的数量。
- `apriv verify --root ROOT --baseline RECORD` 执行诊断验证，`RECORD` 指向已保存的 `record.json`。完成后向 stdout 输出 `UNKNOWN` 报告并返回 `2`。整体操作失败时向 stderr 输出错误并返回 `1`。

可信 `PASS`、`DRIFT` 和自定义 Policy 实例的路径仍未实现。

**当前范围之外、本就不存在（不要读成待办工作）**：

- 基于 USN 日志的一致性采集；VSS 快照采集。
- 签名锚点、密钥管理、外部锚定。
- 权限域（DACL/Owner）比较；ADS 内容；硬链接语义。
- 数据库、多 Agent 协作。

目前没有评估结果。`MANIFEST.md` 第 12 节的 fixture 尚未接入测试框架；采集成功也不等于可信：已保存的基线记录 `trust_status: not_evaluated`。在默认策略下，在出现可信完整性引用之前，端到端的诚实结果是 `UNKNOWN`；见 `docs/PRINCIPLES.md` 第 2 节。

## 许可证

Apache License 2.0。详情见 [LICENSE](LICENSE)。
