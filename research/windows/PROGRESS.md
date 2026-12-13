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

### W2-E3：重解析点（**批准前研究 COMPLETE；正式实验未批准**）

- 状态：**PRE-APPROVAL RESEARCH COMPLETE / FORMAL EXPERIMENT NOT APPROVED**
- 本轮性质：未创建任何 Symlink / Junction / Mount Point；未提权、未改系统配置；只读观测 + 产品代码静态分析 + 代码级差分测试。
- 环境：宿主 Windows 11 家庭版 10.0.26200（NTFS）；账户 `符零`（Administrators deny-only、Medium IL、无 `SeCreateSymbolicLinkPrivilege`、Developer Mode 未启用）。与 E1/E2 的 VirtualBox Guest `10.0.26300` 属不同环境。
- 核心发现（限定本机 NTFS，VERIFIED）：
  - 重解析点是独立文件对象，**链接 FileId ≠ 目标 FileId**；父目录枚举报告的 FileId 等于**链接句柄**的 FileId（Junction、Symlink 均成立）。
  - 产品用 `OPEN_REPARSE_POINT` 打开链接并绑定枚举 FileId；工作区根/祖先为重解析点时拒绝捕获（根 Junction 报 `tag=0xA0000003`；部分 Junction 祖先以 `winerror=5` 失败但仍 fail closed）。
  - 工作区内 Junction 记为 `{"p","t":"o"}`，**不记录目标**，不下降，产生 `unsupported` coverage gap；Junction 指向工作区外时目标内容未进入 manifest（实证无逃逸）。
  - 工作区内 Symlink 记为 `{"p","t":"l","lt":...}`，**不产生 coverage gap**，不验证目标；`lt` 解码与 `os.readlink` 一致（绝对链接）。
  - 产品端到端：对照工作区正常；含 2 Junction 的工作区 2 gaps；含 4 Symlink 的 Office 目录 0 gaps；含 86 个 `IO_REPARSE_TAG_APPEXECLINK` 的 WindowsApps 86 gaps；verify 结果分别为 MATCH/UNKNOWN、MATCH+gap、MATCH+0 gap。
- 关键异常（VERIFIED 现象，根因 UNKNOWN）：
  - OneDrive 云文件夹根：目录枚举报 `0x400`+tag `0x9000701A`，打开句柄报 `0x31`/tag 0/`FSCTL 4390`；产品因此报 `reparse attribute changed ... between enumeration and open` 并中止捕获。访问掩码、共享模式、尾斜杠/verbatim、`OpenFileById` 均无法改变该结论；`fsutil reparsepoint query` 反而能读到云 tag 与 0x6C reparse data。
  - OneDrive 占位符文件 `OneDrive 入门.pdf` 属性为 `0x400020`（`RECALL_ON_DATA_ACCESS`，**非**重解析点），产品会当普通文件读取内容；可能触发按需下载（未实际读取，INFERRED）。
- 关键语义缺口（INFERRED，manifest/compare 结构已 VERIFIED）：
  - Junction 目标变更、未知 tag 变更：manifest 与 root_hash 不变；仅保留 `o` 的 coverage gap，验证不产生 discrepancy。
  - Symlink 目标被替换/删除、目标内容变化：manifest 不变，compare 返回 MATCH 且**无 coverage gap**（`_difference` 仅比较 `lt` 字符串）。
- 限制/UNKNOWN：
  - 相对 Symlink、悬空链接、循环链接、目录 Symlink 的实际行为与错误码未验证（禁止创建链接）。
  - 云占位符内容读取是否触发下载、`fsutil` 与 Win32 分歧根因未验证。
  - 并发“目录替换为 Junction”的 TOCTOU 未做实验。
  - 宿主与 Guest 环境不同，结论不可直接外推。
- 证据：报告 `APRIV_WINDOWS_W2_E3_REPORT.md` 与工具/证据位于外部 DSH 工作区（不进入本仓库；本文件不固化路径）。

---

## 4. 当前实验状态

| 实验 | 状态 |
|---|---|
| W2-01 设计 | **COMPLETE / REVIEWED** |
| W2-E1 文件身份 | **COMPLETE / REVIEWED** |
| W2-E2 硬链接与 ADS | **COMPLETE / REVIEWED** |
| W2-E3 重解析点 | **PRE-APPROVAL RESEARCH COMPLETE / FORMAL EXPERIMENT NOT APPROVED** |
| W2-E4 并发读取 | **NOT STARTED** |
| W2-E5 权限与可见性 | **NOT STARTED** |

尚未执行的实验不得被描述为已验证。E3 正式实验（创建链接、Junction、循环/悬空链接等）**未执行**。

---

## 5. 对 APRIV 产品主线的影响

当前结论（截至本文件）：

- E1、E2、E3 研究暂时只作为平台研究依据。
- 当前**不要求**修改 v0.1.0 的 `SPEC`、`MANIFEST`、`POLICY` 或代码。
- **不要求**产品主线暂停或等待 Windows 研究。
- **不将**研究成果自动转化为新功能。

E3 研究暴露出的候选设计问题（供后续设计审查，不是当前实现要求）：

- 以“已打开对象”而非枚举属性作为重解析点分类权威；枚举/句柄视图分歧应作为 coverage issue 而非整次捕获失败。
- Manifest 为所有 tag 记录 tag 与目标（Junction 目标当前完全未记录），使目标/tag 变更可检测。
- Symlink 目标未验证却无 coverage gap，需显式声明“link target not resolved”。
- `RECALL_ON_DATA_ACCESS` / `RECALL_ON_OPEN` 文件默认不读内容，避免触发云下载。

未来可能影响的设计领域：

- Windows 文件身份采集。
- 硬链接和多路径语义。
- ADS 内容覆盖范围。
- 重解析点处理策略（**本轮新增具体候选**）。
- 并发读取一致性。
- 权限不足与 UNKNOWN 判定。
- 云端占位符/远程数据读取边界（**本轮新增**）。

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

1. **E3 正式实验审批**（仍未批准）。若批准，优先验证：相对/悬空/循环链接、目录 Symlink、Junction 重定向后的 verify 行为、Symlink 目标替换后的 verify 行为。
2. **云占位符读取副作用**（需隔离环境）与 `fsutil`/Win32 分歧根因（可用 ETW/Process Monitor）。
3. E4、E5 未开始，不得提前进入。

注意：

- E3 正式实验需**单独审批**；本轮只读研究不构成批准。
- 创建 Symlink 需要提升令牌或 Developer Mode（本机两者当前均不具备/未启用）。
- 不得把本轮推断（目标替换不可见、云下载触发）写成实验事实。

---

## 8. 证据与文件管理

- 本文件只记录经过审查的研究摘要与证据索引。
- 以下材料**不进入产品仓库**：原始实验截图、原始 JSON 结果、实验脚本、敏感 TPM 信息、临时传输文件、未经审查的完整实验室材料。
- 原始报告与证据目前位于外部 DSH 工作区，按需保留在原位置；本文件不固化外部路径，避免过期引用。
- 外部归档报告（仅索引，不入库；文件名已确认，路径不固化）：
  - `APRIV_WINDOWS_W2_EXPERIMENT_DESIGN.md`
  - `APRIV_WINDOWS_W2_E1_REPORT.md`
  - `APRIV_WINDOWS_W2_E2_REPORT.md`
  - `APRIV_WINDOWS_W2_E3_REPORT.md`（本轮新增：重解析点批准前研究报告）
  - `APRIV_WINDOWS_W1B_EXECUTION.md`
  - `APRIV_WINDOWS_W1B_SUPPLEMENT.md`
- 如后续需要固化证据哈希，应在独立审阅后写入专门证据索引，不得在本文件散落原始数据。

---

## 9. 变更记录

| 日期 | 变更 |
|---|---|
| 2026-12-13 | 建立本文件：记录 W2-01、W2-E1、W2-E2 的研究位置、结论、限制、状态与汇合节点；E3–E5 标记为未开始。 |
| 2026-12-13 | 新增 §10「下一轮会话交接」；未改变任何既有研究结论与状态。 |
| 2026-12-13 | 按用户审阅意见修正外部报告文件名与 E3 设计报告目标文件名。 |
| 2026-12-13 | 新增 W2-E3「批准前研究」：记录重解析点只读研究、产品端到端捕获/校验结果、云文件夹与占位符异常、语义缺口与 UNKNOWN；状态改为 PRE-APPROVAL RESEARCH COMPLETE / FORMAL EXPERIMENT NOT APPROVED；E3 正式实验仍未批准。 |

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
  - W2-E3：**PRE-APPROVAL RESEARCH COMPLETE / FORMAL EXPERIMENT NOT APPROVED**
  - W2-E4：**NOT STARTED**
  - W2-E5：**NOT STARTED**

### 10.2 下一轮唯一任务

**W2-E3 正式实验的审批与（若批准）执行。**

- 正式实验报告/设计目标文件名：`APRIV_WINDOWS_W2_E3_EXPERIMENT_DESIGN.md`（若仍需设计）或按用户当轮指定。
- 保存位置：外部 DSH 工作区；**不进入 APRIV 产品仓库**。
- 明确说明：
  - 本轮只读研究**不是** E3 正式实验，不构成批准。
  - 执行前需用户明确批准，并确认是否允许创建 Symlink/Junction、是否提升令牌、是否启用 Developer Mode。

### 10.3 参考资料

**已确认存在：**

- `research/windows/PROGRESS.md`：当前研究进度与交接基准（仓库内）。
- 外部 DSH 工作区中的以下报告（文件名已确认，路径不固化在本文件）：
  - `APRIV_WINDOWS_W2_EXPERIMENT_DESIGN.md`：E1–E5 总体设计、实验纪律与原始设计约束。
  - `APRIV_WINDOWS_W2_E1_REPORT.md`：W2-E1 执行报告及审查结论。
  - `APRIV_WINDOWS_W2_E2_REPORT.md`：W2-E2 执行报告及审查结论。
  - `APRIV_WINDOWS_W2_E3_REPORT.md`：W2-E3 批准前研究报告（只读证据、产品行为、语义缺口）。
  - `APRIV_WINDOWS_W1B_EXECUTION.md`：W1-B 主报告（Windows Guest 环境、账户及安全配置背景）。
  - `APRIV_WINDOWS_W1B_SUPPLEMENT.md`：W1-B 补充报告。

**引用纪律：**

- 不得编造外部文件路径、证据哈希或报告内容。
- 引用外部资料前先核实其存在与内容；无法确认时明确标记为 UNKNOWN。

### 10.4 E3 设计/实验范围

至少研究：

- Symlink（文件/目录符号链接）。
- Junction（目录联接）与 Volume Mount Point。
- Reparse Tag 的识别与区分。
- 链接本身与目标对象的区别（FileId 绑定）。
- 目标解析行为（SubstituteName/PrintName/Flags）。
- 悬空链接、循环链接、深度限制。
- 不跟随链接的 API 行为。
- 枚举视图与打开句柄视图分歧（云文件夹）。
- 云占位符（`RECALL_ON_*`）内容读取边界。

重点回答：

**APRIV 如何可靠地区分重解析点本身与其指向的目标，并验证采集过程是否遵守不跟随链接的策略？**

不得预先把任何尚未验证的 API 行为写成实验结论。

### 10.5 明确禁止事项（除非用户另行批准）

- 不创建 Symlink 或 Junction（正式实验需单独批准）。
- 不修改 Developer Mode。
- 不修改 ACL。
- 不修改 UAC、TPM、BitLocker、Secure Boot。
- 不部署 Windows Service。
- 不创建新账户。
- 不操作 VM 快照。
- 不修改 VM 配置、磁盘和网络。
- 不修改 APRIV 产品代码或规范。
- 不进入 E4 或 E5。

### 10.6 下一轮结束条件

- 完整覆写 `research/windows/PROGRESS.md`。
- 更新交接章节，记录 E3 正式实验的实际状态（仍为未批准，除非用户批准）。
- 提供 Git diff 和变更范围核对。
- 停止工作，等待用户审阅。

---

`W2 RESEARCH PROGRESS RECORD — WAITING FOR USER REVIEW AND COMMIT`
