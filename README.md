APRIV

Agent Post-Rollback Integrity Verifier

Don't trust the rollback. Verify the state.

APRIV is a project focused on independent verification of system integrity after AI Agent rollback operations.

A rollback operation reporting success does not necessarily mean that the system has truly returned to its expected state. APRIV aims to address this gap by making post-rollback integrity independently verifiable through observable evidence.

---

The Problem

AI Agents are increasingly capable of interacting with files, databases, applications, services, and external resources.

When an Agent makes a mistake, rollback mechanisms may attempt to restore the affected system to an earlier state.

However, a successful rollback report does not guarantee complete recovery.

Some changes may remain. Some resources may only be partially restored. Different parts of a system may become inconsistent. In some cases, the actual recovery result may simply be impossible to determine.

How can we know whether a rollback actually worked?

This is the question APRIV seeks to address.

What APRIV Aims to Do

APRIV aims to provide an independent perspective on post-rollback system integrity.

Its central purpose is to evaluate whether the observed state satisfies predefined recovery requirements, rather than simply trusting the rollback mechanism's own claims.

APRIV is designed around the following principles:

- Independence: Verification should not rely exclusively on the Agent or rollback mechanism being evaluated.
- Read-Only: Verification should not intentionally modify the state being examined.
- Evidence-Based: Conclusions should be supported by identifiable and traceable evidence.
- Fail-Closed: Insufficient or unreliable evidence must not be treated as successful verification.
- Explicit Scope: Verification conclusions must clearly state their boundaries and limitations.
- Extensibility: The verification concept should be applicable to different types of system state.

Verification Outcomes

APRIV defines three fundamental verification outcomes:

Result| Meaning
PASS| All required checks within the declared scope are satisfied.
DRIFT| A confirmed difference from the expected recovery requirements is detected.
UNKNOWN| Available evidence is insufficient to reach a reliable conclusion.

An important principle: UNKNOWN is not PASS.

A system must not be declared successfully recovered merely because verification is incomplete or evidence is unavailable.

Project Vision

APRIV envisions a general approach to post-rollback integrity verification across heterogeneous Agent environments.

Its long-term scope may include:

- File systems and databases
- Application and service state
- Agent memory and internal state
- External services and remote resources
- Multi-Agent environments
- Other observable state domains

The project aims to make recovery results more transparent, verifiable, and accountable.

These are long-term directions, not claims about currently available capabilities.

Documentation

- "English Specification" (docs/SPEC.md)
- "简体中文规格说明" (docs/SPEC.zh-CN.md)

Project Status

APRIV is currently in its initial specification and research stage.

The project is establishing its conceptual foundations and defining the boundaries of independent post-rollback verification.

Its scope and direction will continue to evolve through research, evaluation, and development.

License

APRIV is distributed under the GNU General Public License v3.0 (GPL-3.0).

See "LICENSE" (LICENSE) for details.

---

APRIV

Agent 回滚后完整性验证器

不要相信回滚报告，要验证真实状态。

APRIV 是一个专注于 AI Agent 回滚后系统完整性独立验证的项目。

回滚操作报告成功，并不意味着系统真的恢复到了预期状态。APRIV 希望解决这一问题，使回滚后的完整性能够通过可观测证据得到独立验证。

---

问题背景

AI Agent 正逐渐具备操作文件、数据库、应用程序、服务以及外部资源的能力。

当 Agent 出现错误时，回滚机制可能尝试将受影响的系统恢复到较早的状态。

然而，回滚报告成功并不能保证系统已经完整恢复。

部分修改可能仍然残留，部分资源可能只得到不完整的恢复，不同系统状态之间也可能出现不一致。在某些情况下，实际恢复结果甚至无法被可靠判断。

我们如何知道一次回滚是否真的成功？

这是 APRIV 希望解决的核心问题。

APRIV 的目标

APRIV 旨在为回滚后的系统完整性提供一个独立的评估视角。

其核心目标是判断实际观测到的状态是否满足预先定义的恢复要求，而不是简单相信回滚机制自身给出的结论。

APRIV 遵循以下核心原则：

- 独立性（Independence）： 验证不应完全依赖被评估的 Agent 或回滚机制。
- 只读性（Read-Only）： 验证不应主动修改正在被检查的状态。
- 基于证据（Evidence-Based）： 验证结论应当有可识别、可追溯的证据支持。
- 失败关闭（Fail-Closed）： 证据不足或不可靠时，不得将其视为验证成功。
- 明确范围（Explicit Scope）： 验证结论必须清楚说明自身的适用范围和局限。
- 可扩展性（Extensibility）： 验证理念应能够适用于不同类型的系统状态。

验证结果

APRIV 定义了三种基本验证结果：

结果| 含义
PASS| 声明范围内的所有必要检查均已满足。
DRIFT| 检测到与预期恢复要求之间已经确认的差异。
UNKNOWN| 现有证据不足以得出可靠结论。

一个重要原则：UNKNOWN 不等于 PASS。

不能仅仅因为验证不完整或缺少证据，就宣称系统已经成功恢复。

项目愿景

APRIV 希望建立一种适用于异构 Agent 环境的通用回滚后完整性验证理念。

长期研究范围可能包括：

- 文件系统与数据库
- 应用程序及服务状态
- Agent 记忆与内部状态
- 外部服务与远程资源
- 多 Agent 环境
- 其他可观测的状态域

项目希望让恢复结果更加透明、可验证、可追溯。

以上属于长期发展方向，并不代表这些能力目前已经实现。

项目文档

- "English Specification" (docs/SPEC.md)
- "简体中文规格说明" (docs/SPEC.zh-CN.md)

项目状态

APRIV 目前处于初始规格定义与研究阶段。

项目正在建立概念基础，并明确回滚后独立完整性验证的边界。

后续方向将通过研究、评估和开发逐步完善。

许可证

APRIV 使用 GNU General Public License v3.0（GPL-3.0）许可证发布。

详情请参阅 "LICENSE" (LICENSE)。
