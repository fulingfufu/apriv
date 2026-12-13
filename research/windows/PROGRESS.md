# APRIV Windows 平台安全研究 · 进度与交接记录

- 文件：`research/windows/PROGRESS.md`
- 研究线：Windows 平台文件采集可信度与安全边界（独立平台安全研究线）
- 最近更新：2026-12-13
- 维护方式：每轮 Agent 任务完整覆写本文件；由用户审阅并亲自 commit
- 本轮性质：**研究收敛与交接**；未执行实验、未创建重解析点、未读取云内容、未修改产品代码/规范、未 commit

---

## 1. 研究定位与纪律

**研究主题**：APRIV Windows 平台文件采集可信度与安全边界。

**定位**：独立平台安全研究线；研究结论不自动构成产品规范、功能承诺或实现要求。

**纪律**：

- 不擅自修改 `SPEC`、`MANIFEST`、`POLICY` 或产品代码。
- 不把未验证推断写成实验事实。
- 实验逐项设计、逐项审批、逐项执行；未经批准不进入下一实验。
- 结论区分 **VERIFIED / DOCUMENTED / INFERRED / UNKNOWN**；UNKNOWN 不自动升级为 PASS。
- 原始证据/脚本不默认进入产品仓库。
- 每轮完整覆写本文件，由用户审阅并亲自 commit。

---

## 2. 研究流程回顾（按实际发生顺序）

| 阶段 | 解决的问题 | 主要成果 | 与他阶段关系 |
|---|---|---|---|
| **W2-01 实验设计** | Windows 采集实验如何分组、如何审批、如何回滚 | E1–E5 分组、权限矩阵、证据与风险方案 | 为 E1–E5 提供纪律与边界 |
| **W2-E1 文件身份** | 路径之外是否有对象身份；替换/重建/多路径如何区分 | Volume Serial + 128-bit FileId 可绑定；路径≠对象；身份≠内容 | 为 E2/E3 提供“对象绑定”基础 |
| **W2-E2 硬链接与 ADS** | 多路径同一对象、ADS 是否影响内容范围 | 硬链接共享 FileId；默认流哈希不含 ADS；ADS 范围需显式声明 | 为 E3 的“多路径/内容范围”提供对照 |
| **W2-E3 批准前研究** | 重解析点是否可识别、是否会被跟随、云对象视图是否一致 | 链接/目标 FileId 分离；Junction `o`+gap；Symlink `l`+`lt`；OneDrive 视图分歧；RECALL 风险 | 形成 E3 研究结论与 UNKNOWN 清单 |
| **W2-E3 独立审查** | 报告/工具/证据/产品行为是否一致；R1–R8 是否可采纳 | 2 MAJOR / 4 MODERATE；R 裁决；审批条件 | 驱动报告 v2 勘误 |
| **W2-E3 报告 v2 勘误** | 修正事实错误、过度概括、证据引用、规范对应 | F1–F7 已处理；R2 三入口边界；MATCH≠PASS | 形成可信的研究基线 |
| **W2-E3-A 方案准备** | 哪些本地重解析点行为仍 UNKNOWN；如何安全验证 | A1–A6 场景、M1/M2/M3 分层、权限/清理/批准清单 | 形成待审批的 E3-A 方案（v3 §9.2） |

**阶段关系**：E1 的身份结论是 E2/E3 的绑定基础；E3 研究暴露语义缺口，独立审查纠正报告，v2 勘误固化结论，E3-A 方案只针对仍未验证的本地行为。E3-A 不重复 E1/E2/E3 已完成的研究。

---

## 3. 当前真实状态

| 项 | 状态 |
|---|---|
| W2-01 设计 | **COMPLETE / REVIEWED** |
| W2-E1 文件身份 | **COMPLETE / REVIEWED** |
| W2-E2 硬链接与 ADS | **COMPLETE / REVIEWED** |
| W2-E3 批准前研究 | **PRE-APPROVAL RESEARCH COMPLETE** |
| W2-E3 独立审查 | **COMPLETE**（见独立审查报告） |
| W2-E3 报告 v2 勘误 | **COMPLETE**（F1–F7） |
| W2-E3 报告 v3 | **COMPLETE**（v2 + §9.2 E3-A 方案） |
| W2-E3-A 正式实验 | **PLAN PREPARED / NOT APPROVED / NOT EXECUTED** |
| W2-E3-B 云召回 | **NOT STARTED / NOT APPROVED** |
| W2-E4 并发读取 | **NOT STARTED** |
| W2-E5 权限与可见性 | **NOT STARTED** |

**授权状态**：当前**没有任何正式实验授权**；E3-A 方案准备完成不等于获批；E3-B/E4/E5 未开始。

**实验目录**：`C:\APRIV\lab\w2\e3` **不存在**（`C:\APRIV` 也不存在）；E3-A 执行前需用户批准创建。

**报告与进度一致性**：

- 主报告版本为 **v3**（含 v1 研究、v2 勘误、v3 E3-A 方案；见报告 §11 修订记录）。
- 本进度文件与主报告一致：E3-A **PLAN PREPARED / NOT APPROVED**；E3-B/E4/E5 未开始；无正式实验授权。
- 独立审查报告单独存在，不在主报告中重复全文；主报告只引用其结论与位置。

---

## 4. 已有成果与关键结论（证据等级）

> 详细证据见主报告与独立审查报告；本表只保留结论与等级，供下一轮快速判断。

| # | 结论 | 等级 | 边界 |
|---|---|---|---|
| 1 | Volume Serial + 128-bit FileId 可在采集期绑定文件对象；同路径可指向不同对象，不同路径可指向同一对象 | VERIFIED（E1，本机 Guest 卷） | FileId 不是跨时间永久身份；高 64 位为 0 仅代表已测卷，不能外推 |
| 2 | 硬链接共享同一 FileId；删除单链接不删对象；默认流哈希不含命名 ADS | VERIFIED（E2，本机 NTFS） | ADS 权限拒绝、跨卷未测 |
| 3 | 重解析点是独立对象：链接 FileId ≠ 目标 FileId；父目录枚举 FileId = 链接句柄 FileId | VERIFIED（本机 6 个 Junction/Symlink 样本） | 不泛化为全平台；未测全部 tag 类型 |
| 4 | 产品行为：Junction `o`+coverage gap、不记录目标、不下降；Symlink `l`+`lt`、不产生 gap、不验证目标；APPEXECLINK `o`+gap | VERIFIED（T4/T5/T7） | 该 `l`/`o` 行为符合 v0.1.0 `MANIFEST.md`（DOCUMENTED），不是实现偏离规范 |
| 5 | OneDrive 云文件夹：作为**扫描子项**时产品中止；作为**根/祖先**时 `open_root_context` 接受 | VERIFIED（`repro_cloud_folder.txt`、`cloud_root.txt`） | 根/祖先无 index 视图；远程语义/召回 UNKNOWN |
| 6 | `RECALL_ON_DATA_ACCESS`/`RECALL_ON_OPEN` 的属性含义有官方文档；产品未处理这些位 | DOCUMENTED + VERIFIED（属性） | 实际召回是否触发、`OPEN_NO_RECALL` 保护效果 = UNKNOWN |
| 7 | `compare MATCH` 不等于最终 verdict `PASS`；当前 `classify.py` 无 PASS 路径 | VERIFIED（HEAD 3723032 代码 + verify 输出） | 并发工作树改动未审阅；若合并需重新核对 |
| 8 | 当前 MANIFEST 规定 `lt` “unmodified, not resolved”、`o` 必产生 gap；R3/R4 是规范变更提案 | DOCUMENTED（`MANIFEST.md`） | 不是当前实现热修；需版本化 |
| 9 | R2 必须按入口分级：根/祖先无 index 视图；子项才有“枚举+句柄+FileId”三者 | VERIFIED（代码）/ INFERRED（安全边界） | 根/祖先云对象的 index tag 检测与安全结论 UNKNOWN |
| 10 | E3-A 六个场景（相对/悬空/循环/目录 Symlink、Junction 重定向、目标替换/删除）仍未执行 | UNKNOWN | 需批准、权限与 lab；不得用推断替代 |

---

## 5. E3-A 方案摘要（PLAN PREPARED / NOT APPROVED）

**目标**：本地 NTFS、专用 lab 内，验证相对文件 Symlink、悬空 Symlink、循环/深度、目录 Symlink、Junction 重定向、Symlink 目标替换/删除。

**测量分层**（不得混用）：

- **M1 链接元数据**：`OPEN_REPARSE_POINT` + attrs/tag/FileId/FSCTL（Substitute/Print/Flags）/final path；不跟随、不读内容。
- **M2 目标元数据**：正常打开目标，取 FileId/attrs/size；不读内容。
- **M3 目标内容**：直接读 lab 内目标并哈希（需批准）；不得通过链接读。
- **P 产品观测**：capture/verify 的 manifest/record/verdict。

**场景**：A1 相对文件 Symlink；A2 悬空 Symlink；A3 循环/深度（自环、双环、64 文件链、64 目录链）；A4 目录 Symlink；A5 Junction 重定向；A6 目标替换/删除（scope 内/外）。

**环境/权限前置**：

- 账户 `符零`：Administrators deny-only、Medium IL；**无** `SeCreateSymbolicLinkPrivilege`；Developer Mode 未启用。
- 文件/目录 Symlink：需用户二选一——**提升令牌** 或 **Developer Mode**（含回滚）；否则相关场景 UNKNOWN。
- Junction：预计普通权限即可（未实测）；失败记 UNKNOWN，不提权绕过。
- `C:\APRIV\lab\w2\e3` 不存在，创建需批准。
- 产品版本：E3-A 必须固定 HEAD `3723032` 或使用用户审阅过的版本；未审阅并发改动不得混用。

**用户必须批准**（逐项，见报告 §9.2.9）：E3-A 执行；symlink 权限路径；Junction 创建/重定向；lab 内目标改写/删除；直接读目标内容；运行产品 capture/verify；创建 lab；结束清理；不使用用户数据/云目录/VM 快照；agent 不 commit。

**清理/回滚**：先删链接（`FSCTL_DELETE_REPARSE_POINT`/删除链接对象，不删目标）→ 删目标 → 删场景目录；验证 lab 内无重解析点、无 lab 外写入；删除 lab；若启用 DevMode 删除对应值；若用提升进程结束进程。

**E3-A/E3-B 边界**：E3-A 不验证云端/远程语义、`RECALL_*`、`OPEN_NO_RECALL` 保护效果；E3-B 独立另案（隔离 VM/测试账户，不得用用户 OneDrive）。

---

## 6. Git 与工作区（只读记录，未处理并发改动）

| 项 | 当前事实 |
|---|---|
| 分支 | `main` |
| HEAD | `3723032`（`fix文档`，2026-12-13 21:26，作者 `fulingfufu`） |
| 近期提交 | `eb84875`（`kimi审查`）、`f713bd6`（`ci`）、`3723032`（`fix文档`）；`bda5565` 为祖先 |
| reflog | 仅 commit；无 reset/checkout/分支切换 |
| 本会话修改 | 仅 `research/windows/PROGRESS.md`（本文件）；外部工作区的报告/审查报告/证据不在仓库 |
| 并发未提交修改（非本会话、未审阅、未处理） | `README.md`、`README.zh-CN.md`、`docs/PRINCIPLES.md`、`docs/PROGRESS.md`、`src/apriv/{baseline,classify,cli,compare,manifest,report,verify}.py`、`tests/test_verify.py` |
| 并发未跟踪文件（非本会话） | `docs/reviews/KIMI_INDEPENDENT_AUDIT_2026-12-13.md`、`docs/reviews/V_GATE_UNKNOWN_REPORT_FIX.md` |
| Commit | **未 commit**；最终审阅与提交权属于用户 |

**2026-12-14 整理注记（由产品仓库瘦身轮追加，非本文件原会话）**：上表第 130 行所列两个 `docs/reviews/` 文件已于当日移入项目外部档案 `stage1\reviews\`（`KIMI_INDEPENDENT_AUDIT_2026-12-13.md`、`V_GATE_UNKNOWN_REPORT_FIX.md`）。上表各行按当日事实原样保留，未改写。

**注意**：

- `docs/PROGRESS.md` 的修改来自其他会话/任务；本会话**未修改**它。
- 并发产品源码/测试改动**未纳入**本轮研究结论；若它们落地并改变 compare/classify 语义，主报告中基于 HEAD `3723032` 的结论需重新核对。
- 不得删除、改写、暂存或清理上述并发改动。

---

## 7. 后续推进参考流程（不是强制清单）

1. 用户审阅主报告 v3 与独立审查报告，确认是否接受现有结论与 R1–R8 裁决。
2. 用户决定是否批准 **E3-A**，并逐项决定 symlink 权限路径（提升/DevMode/拒绝）、Junction、目标改写、直接读目标、产品 capture、lab 创建与清理。
3. 若批准：按报告 §9.2 执行 E3-A，逐场景采集 M1/M2/M3/P，独立清理；任何 lab 外改动/误删目标/挂起立即停止。
4. E3-A 结果审查；必要时修订报告；明确哪些结论从 UNKNOWN 升级，哪些仍 UNKNOWN。
5. 根据证据价值**独立决定** E3-B（云召回）是否开展、需要什么隔离环境与证据；不做则明确记录。
6. 根据实际研究价值**独立决定** E4、E5 是否继续；它们是可选方向，不是必须完成的清单。
7. 将经审查的结论与产品设计/规范/实现决策衔接：通过设计审查决定是否提出 SPEC/MANIFEST/POLICY 变更；研究结论不自动生效。

> 以上顺序可调整、合并或终止；是否继续研究由证据价值和实际问题决定，不由本文件锁定。

---

## 8. 下一轮交接信息

### 8.1 首先阅读

1. 本文件（`research/windows/PROGRESS.md`）：状态、流程、UNKNOWN、审批项。
2. `APRIV_WINDOWS_W2_E3_REPORT.md`：§0 结论、§5.4 R2 三入口、§9.2 E3-A 方案。
3. `APRIV_WINDOWS_W2_E3_INDEPENDENT_REVIEW.md`：§0 摘要、§4 R1–R8、§5 问题清单、§6 缺失证据。
4. 需要身份/硬链接背景时再读 `APRIV_WINDOWS_W2_E1_REPORT.md`、`APRIV_WINDOWS_W2_E2_REPORT.md`。
5. 需要做产品决策时再读 `docs/MANIFEST.md` 与 `src/apriv/`（注意并发改动）。

### 8.2 当前状态一句话

**E1/E2 已完成并审阅；E3 研究、独立审查、报告 v2/v3 已完成；E3-A 方案已准备但未批准、未执行；E3-B/E4/E5 未开始；无正式实验授权；HEAD `3723032`；工作区有非本会话并发修改，未处理。**

### 8.3 已经经过独立审查的结论

- 链接/目标 FileId 分离（6 样本）、Junction `o`+gap、Symlink `l`+`lt`、APPEXECLINK `o`+gap：审查复核通过。
- OneDrive 根/祖先被接受、子项中止：审查修正并通过。
- 访问矩阵、T1 计数、证据溯源、MANIFEST 规范对应：审查指出并已在 v2 修正。
- R1–R8：审查已给裁决；R2 原案被拒绝，改为三入口分级。

### 8.4 仍为 UNKNOWN / 待解决

- 相对/悬空/循环链接、目录 Symlink、Junction 重定向、Symlink 目标替换/删除的实际行为（E3-A 未执行）。
- 根/祖先云文件夹的 index tag 检测；三种入口的 `RECALL_*` 实际行为；`OPEN_NO_RECALL` 保护效果。
- `fsutil` 与 Win32 视图分歧根因；`Application Data` LIST 错误 5 根因。
- 并发 `manifest.py`/`compare.py`/`classify.py` 等改动落地后的实际语义（未审阅）。
- E3-B 云召回；E4 并发一致性；E5 权限可见性。

### 8.5 值得继续研究的问题（按价值判断，不是清单）

- E3-A 的六类链接行为：直接影响“不跟随/身份/对比”是否在实际场景成立。
- 根/祖先云对象的检测与远程数据边界：影响 R2/ R5 是否可安全落地。
- 云召回（E3-B）是否值得开展：取决于是否能隔离环境、是否有真实产品风险。
- 并发一致性（E4）：若产品要在采集期给出更强保证，价值高；否则可暂缓。

### 8.6 需要用户审批的操作

- 创建 Symlink/Junction/Mount Point；启用 Developer Mode 或提升令牌。
- 创建 `C:\APRIV\lab\w2\e3`；在 lab 内改写/删除目标；直接读目标内容。
- 运行产品 capture/verify 于 lab；E3-A 清理。
- E3-B 隔离环境与云操作。
- 任何 commit（仅用户）。

### 8.7 避免重复工作

- 不重跑 E1/E2/E3 已完成的只读探针/捕获，除非要验证并发产品改动或新环境。
- 复用现有证据与哈希（主报告 §8、独立审查 §10.2）；不要复制整份报告。
- E3-A 只做未验证的六类场景；不要重复 Junction/Symlink 基础身份（已由 E3 研究覆盖）。
- 若要研究产品语义，先固定 HEAD/审阅版本，避免与并发工作树混淆。

### 8.8 研究成果如何转为技术决策

- 先在设计审查中把研究结论转成候选变更（R1–R8 仅为候选）。
- MANIFEST/SPEC/POLICY 变更需版本化与独立评审；R3/R4 尤其如此。
- 不因研究结论自动修改产品代码；不把 UNKNOWN 写成实现要求。
- 任何“错误 PASS”风险优先提交主线评估；当前实现无 PASS 路径，但仍需防止未来策略/消费方误读 MATCH。

---

## 9. 文件与证据索引

- 主报告：`APRIV_WINDOWS_W2_E3_REPORT.md`（v3，681 行；SHA-256 前 16 位 `C37901D4CD67267B`）
- 独立审查：`APRIV_WINDOWS_W2_E3_INDEPENDENT_REVIEW.md`（415 行；`DF521F80F9699A9D`）
- 本文件：`research/windows/PROGRESS.md`
- E1/E2/W1-B 报告：文件名见 §2/§8.1；路径不固化，按外部工作区定位。
- 证据与工具：外部 `apriv-windows-lab\w2e3\`（含 `review_evidence/`）；不入库，不复制到本文件。

**引用纪律**：不编造路径/哈希/结果；引用前先核实；无法确认标 UNKNOWN。

---

## 10. 变更记录

| 日期 | 变更 |
|---|---|
| 2026-12-13 | 建立本文件（W2-01/E1/E2 索引；E3–E5 未开始）。 |
| 2026-12-13 | 新增交接章节；未改变既有结论。 |
| 2026-12-13 | 按审阅意见修正外部报告文件名。 |
| 2026-12-13 | 新增 W2-E3 批准前研究（只读；E3 未批准）。 |
| 2026-12-13 | 新增 W2-E3 独立审查（2 MAJOR/4 MODERATE；R1–R8 裁决）。 |
| 2026-12-13 | 新增 W2-E3 报告勘误 v2（F1–F7）。 |
| 2026-12-13 | 新增 W2-E3-A 方案准备（§9.2、A1–A6、M1/M2/M3、权限/清理/批准清单）；PLAN PREPARED / NOT APPROVED。 |
| 2026-12-13 | 研究收敛与交接：统一报告 v3 与进度状态；补充研究流程回顾、关键结论等级、当前状态、后续参考流程、下一轮交接信息；修正“报告 v2 COMPLETE”状态漂移；记录当前 Git 与并发改动；未执行实验、未 commit。 |

---

`W2 RESEARCH HANDOFF — E3-A PLAN PREPARED / NOT APPROVED — NO FORMAL EXPERIMENT AUTHORIZATION — WAITING FOR USER REVIEW AND COMMIT`
