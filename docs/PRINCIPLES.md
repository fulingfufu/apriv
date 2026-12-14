# APRIV 开发原则与当前 MVP 范围

**建立日期**：2026-12-13　**地位**：项目最高开发指导原则（用户确认）　**适用范围**：本仓库全部文档、代码与审查活动

> 本文不是规范条文，不定义 Manifest/Policy 格式，也不替代 `SPEC.md`、`MANIFEST.md`、`POLICY.md`。
> 它的作用是：当项目文档、流程与它冲突时，**以本文为准**；当实现与文档进度不一致时，**以实现为准并如实记录**。

---

## 1. 五条开发原则（原文）

1. APRIV 以**实际项目成果**为中心，文档与实现相辅相成、共同演进。
2. 文档反映并指导实践，实践检验并推动文档修正，**二者不设绝对先后**。
3. 开发过程允许粗糙，**结论必须诚实**。跑通优先于完美，**但不优先于 fail-closed**。
4. 任何 **PASS** 都必须建立在**真实、充分且可复核**的比对证据之上；证据不足时，应如实报告 **UNKNOWN**。
5. **不追求预先定义所有问题**，也不以文档的完整程度代替软件进展。

## 2. 当前 MVP 范围（唯一推进目标）

**核心链路**：

```
capture → compare → classify → report
```

**目标**：让一个**真实 fixture** 完成可运行、可复核的验证闭环，并输出 `PASS` / `DRIFT` / `UNKNOWN` 之一。

**"闭环可运行"的最低判据**（四条同时成立）：

1. `apriv capture` 能对真实 NTFS 目录产出合法 manifest；
2. `apriv verify` 加载选定基线，完成 join、分类并生成报告；
3. 报告包含 `comparison`（`performed`/`outcome`）、`discrepancies`、`coverage_gaps`、`result`、`result_reasons`/`result_reason` 与 `limitations`；
4. 同一 fixture 重复执行结果一致，且判定可由报告自身材料复核（不依赖作者口头解释）。

首个 Windows/NTFS 普通文件 fixture 已满足上述判据。改写前后文件大小相同，完成比较后得到 `DIFFERENCES` 和诊断性 `UNKNOWN`。 [实现进度与验证记录](PROGRESS.md)

**当前判定边界**

当前 CLI 只应用内置 `apriv-default`（`0.1.0`）。`MANIFEST` §8.1 禁止在 0.1.0 将 `integrity` 记为 `established`，默认 Policy 则要求完整性和受保护引用。T 类原因（包括 `integrity_reference`、`unsigned_baseline`、`baseline_dimension:*`）阻断可信 `PASS` 和 `DRIFT`。当前分类器只产出 `UNKNOWN`。join 完成后的 `MATCH` / `DIFFERENCES` 均为诊断结果。

自定义 Policy 加载与校验、可信判定均属能力缺口。今后若实现宽松 Policy 的路径，仍须遵守证据、覆盖与信任边界要求，按 `POLICY.md` §4 显式引用该实例，并在报告 `limitations` 中说明各项放宽。

**禁止**：为凑出 PASS 而修改默认策略、伪造锚点、或把 `UNKNOWN` 表述为"已验证通过"。

## 3. 明确不在当前实现范围（如实标注"不存在"，不作为工作要求）

| 项 | 当前状态 | 说明 |
|---|---|---|
| USN 日志一致性采集 | **不存在** | 代码无 USN 调用；属后续一致性方案候选 |
| VSS 快照采集 | **不存在** | 代码无 VSS/COM 调用 |
| 签名锚点、密钥管理 | **不存在** | `MANIFEST` §8.1、§13 将签名方案列为 open question |
| 外部锚定 / 第二台设备 | **不存在** | 同上 |
| 数据库 / 多 Agent 协作 | **不存在** | `MANIFEST` §14 明确域外 |
| 权限域（DACL/Owner）严格比较 | **不存在** | `MANIFEST` §1.2 明示为域外 |
| ADS / 硬链接的内容验证 | **不存在** | 报告已有类别级域外限制声明，采集器没有逐对象探测。见 §4 第 4 条 |
| 0.2 文档族、46 行 `MVP-WIN` 验收集 | **未实施** | 属设计稿内容，不是当前阻塞 |

**纪律**：上表各项可以出现在文档的"未来方向 / 已知限制"段落，**不得**被改写成"当前阶段待完成事项""进入验收的前置条件"，也不得据此扩大 MVP 工作量。

## 4. fail-closed 底线（"跑通优先"不得跨越的部分）

以下五条是**安全性与结论可信度**的底线，任何"先跑通"都不得绕过：

1. **根不可观测 ≠ 空树**：根缺失、非目录、无法枚举、采集期间不稳定，一律是**操作错误**，不产报告、不产 `result`（`MANIFEST` §2.4、§10.3.1）。
2. **证据不足 ≠ PASS**：`coverage_gaps` 非空时不得 PASS；`UNKNOWN` 必须带**非空原因**，不得出现"空原因的 UNKNOWN"。
3. **操作失败不得伪装成判定**。单对象读取失败若能用合法 Manifest 条目表达，应保留 `obs`，由 join 生成覆盖缺口。已读取的候选证据触发 V 类前置条件时，报告为 `UNKNOWN / NOT_PERFORMED`。基线文件读取、工作区采集或 join 整体失败走操作错误出口。
4. **不得静默假定相等**。ADS 和硬链接按类别披露为域外。发现不可解析对象或 `obs` 标记时记录覆盖缺口。`MATCH` 仅说明 join 未产生差异记录，仍须披露覆盖缺口。
5. **不得夸大**：`PASS` 只主张声明范围内的事；"重算 manifest 摘要"≠"验证了原始文件内容"。

## 5. 文档角色（哪些是规范、哪些是历史、哪些是设计稿）

| 文档 | 角色 | 当前是否更新 |
|---|---|---|
| `README.md` / `README.zh-CN.md` | 项目入口、CLI 用法和测试入口 | **随状态更新** |
| `docs/SPEC.md` / `docs/SPEC.zh-CN.md` | 英文规范及中文译本，定义目标能力与判定语义 | 同步实现状态栏 |
| `docs/MANIFEST.md` | 域 profile，定义 Manifest、投影、`root_hash`、比较、报告和向量 | 同步实现状态栏与章节引用 |
| `docs/POLICY.md` | `apriv-policy/0.1` 字段与判定门槛 | 同步实现状态栏 |
| `docs/PROGRESS.md` | **唯一权威进度**（仓库与阶段状态、实现、自测、独立审查、正式验收和下一步） | **每轮完整覆写** |
| `docs/reviews/FIRST_FIXTURE_REVIEW.md` | 首个真实诊断闭环的独立审查、实测证据与范围 | 保留原结论，以注明日期的后续说明记录变化 |
| `docs/reviews/CI_IMPLEMENTATION_REPORT.md` | CI 配置、本地验证与 GitHub Actions 证据 | 随可核验记录更新 |
| `docs/reviews/DOC_REPAIR_*.md` | 文档修复及一致性检查记录 | 按任务留档；提交并验收后移入外部档案 |
| `docs/reviews/TARGETED_FIX_*.md` | 定向核查、修复和本机复测记录 | 按任务留档 |
| 项目外部档案 `F:\APRIV-archive`（`stage1\` 下的独立审查原文、历史交接、各轮修复记录） | 历史审查、实验原始证据与决策记录，**不是仓库内容** | 只读引用；需要原文时到档案查，不上移回仓库 |
| `research/windows/PROGRESS.md` | 并行 Windows 研究线自有进度 | **本项目不得修改** |
| `F:\APRIV\` 根下的统一稿 v1.0.1、其 Kimi 审查、阶段 1 只读核查报告 | 阶段 1 待裁定材料（**不在仓库内**） | 阶段 1 验收后移入外部档案 |

## 6. 修订纪律

1. **最小改动**：只为"让文档与事实一致"而改，不为形式统一重写整篇。
2. **不伪造**：不得把未实现写成已实现、把未运行写成已验证、把建议写成决定。
3. **字节级契约须版本化**：投影/`root_hash` 输入、差异 kind 与原因顺序、空根语义、canonical 编码，改动必须显式版本化并拒绝旧格式，不做"兼容扩展"。
4. **历史留存**：被取代的流程与结论保留原文，移入项目外部档案并登记 sha256（`F:\APRIV-archive\ARCHIVE-MANIFEST.json`）。档案只增不删；产品仓库只保留维护所必需的材料。

---

`PRINCIPLES — MVP = capture → compare → classify → report — FAIL-CLOSED STAYS`
