# APRIV Windows 平台安全研究 · 进度记录

- 文件：`research/windows/PROGRESS.md`
- 研究线：Windows 平台文件采集可信度与安全边界（独立平台安全研究线）
- 最近更新：2026-12-13
- 维护方式：每轮 Agent 任务完整覆写本文件；由用户审阅并亲自 commit

---

## 1. 研究定位

**研究主题**：APRIV Windows 平台文件采集可信度与安全边界。

**研究目标**：验证 Windows 文件系统、采集 API、权限模型及并发读取行为对 APRIV 完整性验证可信度的影响。

**定位**：本研究属于独立平台安全研究线；研究结论**不自动**构成产品规范、功能承诺或实现要求。

---

## 2. 研究纪律

- 研究线与产品开发主线独立推进。
- 不得擅自修改 `SPEC`、`MANIFEST`、`POLICY` 或产品代码。
- 不得把未经验证的推断写成实验事实。
- 实验必须逐项设计、逐项审批、逐项执行。
- 未经批准不得进入下一实验。
- 所有结论必须区分 **VERIFIED / DOCUMENTED / INFERRED / UNKNOWN**。
- **UNKNOWN 不得自动升级为 PASS**。
- 原始证据、脚本和敏感材料不得默认进入产品仓库。
- 每轮 Agent 任务必须完整覆写研究进度文件，由用户审阅并亲自 commit。

---

## 3. 已完成研究

### W2-01：Windows 实验设计

- 状态：**COMPLETE / REVIEWED**
- 实验分组：
  - **E1**：文件身份
  - **E2**：硬链接与 ADS
  - **E3**：重解析点
  - **E4**：并发读取
  - **E5**：权限与可见性
- 执行纪律：实验按 **E1 → E2 → E3 → E4 → E5 串行推进，不并行执行**。

### W2-E1：文件身份

- 状态：**COMPLETE / REVIEWED**
- 核心发现（在已测试的 Windows 11 / NTFS 卷范围内，VERIFIED）：
  - Windows 可通过 Volume Serial Number + 128-bit File ID 识别采集期间的文件对象。
  - 同一路径在不同时间可能指向不同对象。
  - 不同路径可能指向同一文件对象。
  - 内容哈希相同不代表文件对象相同。
  - File ID 不能被描述为永久、跨时间不变的身份。
  - 读取内容时应尽可能通过同一个文件句柄获取对象身份并读取内容，避免路径替换竞态。
- 限制：
  - 实验中 File ID 高 64 位均为 0，仅代表当前测试卷，不能外推。
  - 前后 File ID 一致不能证明读取期间没有原位修改。

### W2-E2：硬链接与 ADS

- 状态：**COMPLETE / REVIEWED**
- 核心发现（在已测试的 Windows 11 / NTFS 卷范围内，VERIFIED）：
  - 多个硬链接路径可以指向同一个文件对象。
  - Link Count 是动态对象元数据，不是永久身份，也不提供无竞态保证。
  - 删除单个硬链接不会使其他链接失效。
  - NTFS 文件可以包含默认数据流和多个命名 ADS。
  - 默认数据流哈希不包含命名 ADS 内容。
  - 完整数据流集合与默认数据流摘要是不同的完整性范围。
- 限制：
  - ADS 权限拒绝场景尚未测试。
  - 跨卷硬链接不属于本实验覆盖范围。
  - 命名流大小必须使用对应数据流的实际大小，不能混用文件级 EndOfFile。
  - 实验结论不自动决定 APRIV 是否必须纳入 ADS。

---

## 4. 当前实验状态

| 实验 | 状态 |
|---|---|
| W2-01 设计 | **COMPLETE / REVIEWED** |
| W2-E1 文件身份 | **COMPLETE / REVIEWED** |
| W2-E2 硬链接与 ADS | **COMPLETE / REVIEWED** |
| W2-E3 重解析点 | **NOT STARTED / NOT APPROVED** |
| W2-E4 并发读取 | **NOT STARTED** |
| W2-E5 权限与可见性 | **NOT STARTED** |

尚未执行的实验不得被描述为已验证。

---

## 5. 对 APRIV 产品主线的影响

当前结论（截至本文件）：

- E1、E2 暂时只作为平台研究依据。
- 当前**不要求**修改 v0.1.0 的 `SPEC`、`MANIFEST`、`POLICY` 或代码。
- **不要求**产品主线暂停或等待 Windows 研究。
- **不将**研究成果自动转化为新功能。

未来可能影响的设计领域：

- Windows 文件身份采集。
- 硬链接和多路径语义。
- ADS 内容覆盖范围。
- 重解析点处理策略。
- 并发读取一致性。
- 权限不足与 UNKNOWN 判定。

---

## 6. 研究线与主线的汇合节点

### 节点 A：当前 v0.1.0 开发期间

研究线独立推进，不干扰主线。

### 节点 B：v0.1.0 六阶段验收后

对照研究成果与现有产品规范，检查是否存在核心语义冲突。

仅对影响产品正确性的问题提出修改评估，不因平台能力差异随意扩大 MVP 范围。

### 节点 C：Windows Adapter 设计阶段

正式将通过审查的研究成果转化为 Windows Adapter 的设计依据和验收要求。

**例外**：如果后续实验发现现有产品设计会导致错误 PASS，应立即提交主线评估，不必等待上述节点。

---

## 7. 下一步

当前唯一建议的下一步：**W2-E3 重解析点实验的独立设计与审查**。

注意：

- E3 **尚未批准**。
- 本轮不得执行 E3。
- E3 设计应重点关注：Symlink、Junction、Reparse Tag、目标解析、悬空链接、循环链接，以及不跟随链接的实际 API 行为。
- E3 设计和执行必须**分开审批**。

---

## 8. 证据与文件管理

- 本文件只记录经过审查的研究摘要与证据索引。
- 以下材料**不进入产品仓库**：原始实验截图、原始 JSON 结果、实验脚本、敏感 TPM 信息、临时传输文件、未经审查的完整实验室材料。
- 原始报告与证据目前位于外部 DSH 工作区，按需保留在原位置；本文件不固化外部路径，避免过期引用。
- 外部归档报告（仅索引，不入库；文件名已确认，路径不固化）：
  - `APRIV_WINDOWS_W2_EXPERIMENT_DESIGN.md`
  - `APRIV_WINDOWS_W2_E1_REPORT.md`
  - `APRIV_WINDOWS_W2_E2_REPORT.md`
  - `APRIV_WINDOWS_W1B_EXECUTION.md`
  - `APRIV_WINDOWS_W1B_SUPPLEMENT.md`
- 如后续需要固化证据哈希，应在独立审阅后写入专门证据索引，不得在本文件散落原始数据。

---

## 9. 变更记录

| 日期 | 变更 |
|---|---|
| 2026-12-13 | 建立本文件：记录 W2-01、W2-E1、W2-E2 的研究位置、结论、限制、状态与汇合节点；E3–E5 标记为未开始。 |
| 2026-12-13 | 新增 §10「下一轮会话交接」：固化当前研究位置、唯一下一步（E3 设计）、参考资料定位、E3 设计范围与报告要求、禁止事项、下一轮结束条件；未改变任何既有研究结论与状态。 |
| 2026-12-13 | 按用户审阅意见修正：§8/§10.3 外部报告改为准确文件名（`APRIV_WINDOWS_W2_EXPERIMENT_DESIGN.md`、`APRIV_WINDOWS_W2_E1_REPORT.md`、`APRIV_WINDOWS_W2_E2_REPORT.md`、`APRIV_WINDOWS_W1B_EXECUTION.md`、`APRIV_WINDOWS_W1B_SUPPLEMENT.md`）；§10.2/§10.5/§10.7 明确 E3 设计报告目标文件名为 `APRIV_WINDOWS_W2_E3_EXPERIMENT_DESIGN.md`，保存于外部 DSH 工作区、不进入产品仓库。 |

---

## 10. 下一轮会话交接

> 本章节供一个**全新会话**仅凭本文件即可接手。除本文件外，无需依赖上一会话的隐式上下文。

### 10.1 当前研究位置

- 研究线：**APRIV Windows 平台安全研究**。
- 当前阶段：**W2**。
- 状态：
  - W2-01：**COMPLETE / REVIEWED**
  - W2-E1：**COMPLETE / REVIEWED**
  - W2-E2：**COMPLETE / REVIEWED**
  - W2-E3：**NOT STARTED / NOT APPROVED**
  - W2-E4：**NOT STARTED**
  - W2-E5：**NOT STARTED**

### 10.2 下一轮唯一任务

**W2-E3：重解析点实验的独立设计与审查。**

- **设计报告目标文件名**：`APRIV_WINDOWS_W2_E3_EXPERIMENT_DESIGN.md`。
- **保存位置**：外部 DSH 工作区；**不进入 APRIV 产品仓库**。

明确说明：

- 下一轮允许开展的是**实验设计**，不是实验执行。
- 设计报告完成后仍不得执行 E3；执行需要**另行审批**。
- 不得在未批准前创建 Symlink/Junction 或进行任何 E3 实机操作。

### 10.3 参考资料

**已确认存在：**

- `research/windows/PROGRESS.md`：当前研究进度与交接基准（仓库内）。
- 外部 DSH 工作区中的以下报告（文件名已确认，路径不固化在本文件）：
  - `APRIV_WINDOWS_W2_EXPERIMENT_DESIGN.md`：E1–E5 总体设计、实验纪律与原始设计约束。
  - `APRIV_WINDOWS_W2_E1_REPORT.md`：W2-E1 执行报告及审查结论。
  - `APRIV_WINDOWS_W2_E2_REPORT.md`：W2-E2 执行报告及审查结论。
  - `APRIV_WINDOWS_W1B_EXECUTION.md`：W1-B 主报告（Windows Guest 环境、账户及安全配置背景）。
  - `APRIV_WINDOWS_W1B_SUPPLEMENT.md`：W1-B 补充报告。

**需要新会话从外部工作区定位：**

- 上述外部报告的**具体文件路径**：需在外部 DSH 工作区中按报告名称定位；本文件不固化路径，避免过期引用。

**当前无法确认位置：**

- 原始实验截图、原始 JSON 结果、实验脚本与临时传输文件：属于外部归档的实验室材料，具体位置待核实，**不进入产品仓库**。

**引用纪律：**

- 不得编造外部文件路径、证据哈希或报告内容。
- 引用外部资料前先核实其存在与内容；无法确认时明确标记为 UNKNOWN。

### 10.4 E3 设计范围

设计报告至少研究：

- Symlink（文件符号链接）。
- Directory Symlink（目录符号链接）。
- Junction（目录联接）。
- Reparse Tag 的识别与区分。
- 链接本身与目标对象的区别。
- 目标解析行为。
- 悬空链接。
- 循环链接。
- 不跟随链接的 API 行为。
- 打开链接本身与打开目标的区别。

重点回答：

**APRIV 如何可靠地区分重解析点本身与其指向的目标，并验证采集过程是否遵守不跟随链接的策略？**

不得预先把任何尚未验证的 API 行为写成实验结论。

### 10.5 E3 设计报告必须包含

1. 研究问题与假设。
2. 实验编号及分组。
3. Windows API 与关键参数。
4. 每个 API 的预期行为及其官方文档依据。
5. 实验步骤草案。
6. 执行账户与权限要求。
7. 是否需要管理员权限及原因。
8. 实验目录与允许修改的对象。
9. 对 Host、Guest、VM、仓库和系统配置的影响。
10. 风险分析。
11. 清理和回滚方案。
12. 预期证据及证据完整性要求。
13. 失败场景和 UNKNOWN 判定。
14. 对 APRIV 采集语义的潜在影响。
15. 尚未解决的问题。
16. 明确的执行前审批清单。

**交付文件名必须为** `APRIV_WINDOWS_W2_E3_EXPERIMENT_DESIGN.md`；保存在外部 DSH 工作区，**不进入 APRIV 产品仓库**。

设计必须沿用 W2-01 的总体纪律，并结合 E1、E2 已验证结果，不得擅自扩大实验范围。

### 10.6 明确禁止事项

- 不创建 Symlink 或 Junction。
- 不修改 Developer Mode。
- 不修改 ACL。
- 不修改 UAC、TPM、BitLocker、Secure Boot。
- 不部署 Windows Service。
- 不创建新账户。
- 不操作 VM 快照。
- 不修改 VM 配置、磁盘和网络。
- 不修改 APRIV 产品代码或规范。
- 不进入 E4 或 E5。

### 10.7 下一轮结束条件

下一轮完成 E3 设计报告后：

- 完整覆写 `research/windows/PROGRESS.md`。
- 更新本交接章节，记录 **E3 设计报告的实际文件名（固定为 `APRIV_WINDOWS_W2_E3_EXPERIMENT_DESIGN.md`）、实际保存位置和审查状态**。
- 明确 **E3 仍然是 NOT APPROVED**，除非用户另行批准。
- 提供 Git diff 和变更范围核对。
- 停止工作，等待用户审阅。

---

`W2 RESEARCH PROGRESS RECORD — WAITING FOR USER REVIEW AND COMMIT`
