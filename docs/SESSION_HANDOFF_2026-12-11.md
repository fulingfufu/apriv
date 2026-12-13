# APRIV 会话交接文档（2026-12-11，第三版·收工交接）

> **历史材料（2026-12-11）**：本文的"三批整改顺序""每批开工须先取得 GPT 裁定"等**流程**，已由 2026-12-13 的开发原则与 MVP 范围（[`docs/PRINCIPLES.md`](PRINCIPLES.md)）取代，仅作历史参考，**不构成当前 MVP 的阻塞清单或开工前置**。
> 文中仍成立的技术事实（空 `entries` 语义缺陷、`lt`/`obs` 冲突、根稳定性信号被丢弃等）**继续有效**，并已收进 `docs/PROGRESS.md` 的"MVP 未解决问题"一节。

> 本文件是**状态交接记录**，不是规范的一部分。它不改变 `docs/MANIFEST.md`、`docs/POLICY.md`、`docs/SPEC.md`、`docs/SPEC.zh-CN.md` 的任何规则；四份规范仍是唯一权威。
>
> 生成依据：本会话内的实际命令输出、四份规范当前文本、用户在 2026-12-11 22:08 粘贴的 Kimi 最终审查报告全文，以及用户下达的任务与决策。凡未实际收到的材料，本文件明确标注为"未收到"。
>
> 本轮（第二版）性质：**只读核对 + 交接整理**。未修改任何规范、代码、测试或 conformance；未 Commit、未 Push；未开始 Stage 2。
>
> 第三版（收工交接，2026-12-11 22:31 任务）性质：**仍只整理交接文档**。新增明日三批次执行计划、已关闭事项台账、开机核对清单、未获批准事项。未修改四份规范任何一字，未改动 `src`/`tests`/`conformance`，未 Commit / Push，未开始 Stage 2。

---

## 0. 版本说明

| 版本 | 时间 | 行数 | 触发 |
|---|---|---:|---|
| 第一版 | 2026-12-11 22:02 | 242 | 第一阶段会话收尾 |
| 第二版 | 2026-12-11 22:24 | 1323 | 收到 Kimi 最终独立审查报告，执行第二轮交接整理 |
| 第三版（本文件） | 2026-12-11 22:48 | 671 | 收工交接；报告全文外置，正文由 1498 行压到 671 行 |

第二版相对第一版的变更：

- 第 1–6 节：保留第一版的项目状态、技术决策与风险记录；第 4 节 Git 状态改为 22:12 现场复核，第 5 节补入实测行数与 sha256。
- 第 7 节：由"审查材料状态"重写为"审查材料状态与来源"，记录最终报告已收到及其唯一载体是对话。
- 新增第 8 节：四类记录分离（Kimi 原始发现／GPT 复核／DSH 执行记录／未决事项）。
- 新增第 9 节：DSH 对报告每条依据的逐条核对（行号、引文、事实基础）。
- 新增第 10 节：材料之间的冲突清单，并列不裁决。
- 新增第 11 节：下一会话启动步骤与当前待处理事项。
- 原第 8、9 节顺延为第 12 节；原附录保留并扩写。
- 新增附录 A：Kimi 最终审查报告全文原样收录（该报告磁盘无原件，仅存在于对话，不收原文则第三方无法复算）。
- 新增附录 B：本轮核对命令与关键输出。

第三版相对第二版的变更（**只整理交接文档，无规范改动**）：

- 第 3 节新增"当前阶段与子任务"独立小节，明确阶段 1 未验收、当前子任务为处理第二轮 P1/P2。
- 第 4、5 节改为 22:36 收工前复核，并确认自 22:24 起仓库无任何文件变动。
- 第 7 节新增 7.4：附录 A 的完整性核对结论。
- 第 8 节新增 8.5：**用户于 22:31 下达的整改目标**，与 Kimi 原文、GPT 复核、DSH 记录分列。
- 第 8.1 节修正一处自身计数错误（CLOSED 应为 13 项，第二版误写 12 项，条目本身未变）。
- 第 11 节重写为"明日执行计划"（开机核对、三批次、每批允许/禁止范围、自检、停止点）。
- 新增第 12 节"已关闭事项台账"、第 13 节"尚未取得用户批准的事项"；原第 12 节工作纪律顺延为第 14 节。
- 新增 §15 行数与文件清单、§16 收工结论；附录 A、附录 B 原样保留。

第三版内的一次结构调整（22:44，用户选择"外置"方案）：

- Kimi 报告全文（758 行）迁至 `docs/reviews/kimi-stage1-final.md`，逐字未改；本文件附录 A 改为指针，§8.1 由 176 行详细复述改为 13 行索引表。
- 本文件行数 1498 → 671；审查依据的可核对性不变（第三方仍可逐字比对原文）。
- 未删任何历史记录：§5、§6、§12、§14 及 §10 冲突清单原样保留。

---

## 1. 项目定位

APRIV（Agent Post-Rollback Integrity Verifier）是一个**独立、只读、基于证据**的回滚后完整性验证工具。

- 它**不执行回滚**，也**不修复**任何被检查对象。
- 它验证回滚后的实际状态是否符合**明确选定**的一份基线。
- 它输出事实与证据，**不替用户决定**是否接受回滚结果。
- 它只处理 Windows + NTFS 下的工作区文件系统状态（v0.1.0 范围）。

职责边界（与代码一致）：`src/apriv/` 目前只有采集端（`baseline.py`、`fs_adapter.py`、`manifest.py`、`canonical.py`、`models.py`、`cli.py`）。`verify.py`、`compare.py`、`classify.py`、`policy.py`、`report.py` 仍是 docstring 空壳（1–5 行），`apriv verify` 返回 2。

---

## 2. 核心判定语义

以当前规范为准，以下是现行规则与出处（行号为当前工作区文件行号，2026-12-11 22:12 复核）。

| 规则 | 内容 | 出处 |
|---|---|---|
| 三态 | PASS / DRIFT / UNKNOWN；UNKNOWN 永远不能自动转成 PASS | `SPEC.md` §10（L510 起，§10.3 UNKNOWN 末句） |
| 启动前置 | 没有明确选定的基线、或所选 Manifest 不可读时，不得启动验证，也不得输出任何结论（可返回操作错误） | `SPEC.md` §9（L502–L504） |
| 差异与缺口分离 | `discrepancies` 只存差异记录；`coverage_gaps` 只存缺口记录 | `MANIFEST.md` §10.2（L368）、§11.1（L569） |
| 比较结果 | `comparison.outcome` 只由**差异记录**决定：无差异记录→`MATCH`（允许有缺口）；≥1 差异→`DIFFERENCES`；未完成→`NOT_PERFORMED` | §10.3.1（L423） |
| 四组合 | 无差异/无缺口→进入 PASS 判定；有差异/无缺口→DRIFT；无差异/有缺口→UNKNOWN；有差异/有缺口→DRIFT 并披露缺口 | §10.3（L410） |
| 缺口不可豁免 | 任意覆盖缺口阻止 PASS；没有任何 Policy 字段可把缺口变成 PASS | §10.3（L410）、`POLICY.md` §5（L115） |
| 同路径双记录 | 同一路径可同时产生差异记录与 `COVERAGE_GAP`，键为 `(p, kind)`，两类都不得丢弃 | §10.2（L380–L398） |
| 原因分类 V/T/P | V 阻断比较；T 阻断可信判定（可保留诊断记录）；P 仅阻断 PASS | §10.3.2（L439） |
| 原因收集 | 步骤 1 一次性收集全部适用原因，与最终判定解耦；T 不吞并 P；不同条件各发 token | §10.3.3（L455）、§10.3.4（L465） |
| reason 规则 | PASS 必空 + `result_reason=null`；DRIFT 可空可非空（空则 null）；UNKNOWN 必非空且首项 | §11.2（L577，规则表 L589–L595） |
| 记录形状 | `{p, kind, baseline, observed}`；缺失侧为 `null`；不得省略或伪造 | §10.2（L390）、§11.1（L569） |
| 完整性 | v0.1.0 无法建立 `integrity`（无持续保护机制）；`declared_only` 不等于 `established` | `MANIFEST.md` §8.1（L296–L313）、§11.3（L599） |
| 信任维度 | 五态：`established`/`declared_only`/`not_established`/`contradicted`/`not_required`；只有 `established` 满足策略 | §11.3（L599） |
| C/I | 只比较 `substantiated` 等级；未声明或未 substantiate 均不满足最低要求 | `MANIFEST.md` §11.5（L619–L621）、`SPEC.md` §6.9（L328） |
| 时间源 | 依赖排序的结论只有 freshness 与 quiescence；分别对应 `baseline_dimension:freshness`（T）与 `quiescence`（P） | §10.4 项 5/8/11（L488、L491、L494） |
| 无结论 | 采集失败（碰撞、自引用基线、根缺失、join 运行期失败）是操作错误，不产验证结论 | §2.3（L63）、§7（L282）、§10.3.1（L435） |

上表是**现行文本的记述**，不是对文本正确性的背书。Kimi 报告指出的若干条正是对上表规则的质疑（见 §8.1 与 §9），在 GPT 复核前不得当作已定论。

---

## 3. 六阶段开发流程

项目计划文件中的阶段编号为 **0–6**；用户在不同任务中称之为"六阶段流程"，通常指阶段 1–6 六个实施阶段，阶段 0 是核对前置。

| 阶段 | 目标 | 边界 |
|---|---|---|
| 0 | 仓库与规范核对 | 只读；输出冲突、差距、依赖与顺序 |
| 1 | 规范冲突修订 | 只改四份规范；不实现代码；需独立审查 |
| 2 | 基线加载与校验 | 实现 baseline 入口；不写 compare |
| 3 | Compare | 只做机械比较，不决定 verdict |
| 4 | Classify + Policy | 依据信任、比较、缺口与策略决定结果 |
| 5 | Report + Verify | 编排与报告；报告不得改变判定 |
| 6 | CLI 与集成验收 | CLI 入口与端到端验收 |

**当前处于阶段 1，尚未验收。** 文档修改接近完成、采集层测试通过（145 passed / 1 skipped），都不能作为阶段 1 通过的依据。第二版新增事实：Kimi 最终报告结论为 **FAIL**，但该结论尚未经 GPT 复核，**不构成本项目的验收结论**。

### 3.1 当前阶段与子任务（收工状态，2026-12-11 22:36）

- **阶段**：1（规范修订与验收）。**未验收。**
- **子任务**：Kimi 已对第一轮修订完成第二轮独立审查（结论 FAIL）；现需按审查报告处理 5 项 P1、5 项 P2、3 项 P3。**本轮尚未对这批问题做任何整改**（四份规范自 20:54 起未再改动，见 §5 的 sha256）。
- **本轮允许做的事**：只整理交接文档（本文件）。
- **本轮明确禁止**：启动阶段 2；修改 `src`、`tests`、`conformance`；Commit / Push；扩大修订范围；把未关闭问题标为已解决。
- **卡点**：GPT 尚未复核 13 条发现与 FAIL 结论；P1-02、P1-03、P1-04 各含一个设计选择需先裁定（见 §13），DSH 不得自行选边。

---

## 4. 当前 Git 状态（2026-12-11 22:36 收工前复核）

```
branch: main
HEAD:   5d8a0fca1b43c94f074585871179d2e8b2ddb713
upstream: main...origin/main（无 ahead/behind 标记）

git status --short
 M docs/MANIFEST.md
 M docs/POLICY.md
 M docs/SPEC.md
 M docs/SPEC.zh-CN.md
?? docs/SESSION_HANDOFF_2026-12-11.md

未跟踪文件：docs/SESSION_HANDOFF_2026-12-11.md（第一版交接文档，本会话新增，未加入 Git）
暂存区修改：无

git diff --stat
 docs/MANIFEST.md   | 362 +++++++++++++++++++++++++++++++++++++++++++----------
 docs/POLICY.md     |  69 +++++-----
 docs/SPEC.md       |  6 +-
 docs/SPEC.zh-CN.md |  6 +-
 4 files changed, 343 insertions(+), 100 deletions(-)

git diff --check
（无输出，退出码 0）
```

与第一版的差异：第一版记为"未跟踪文件：无"，因为当时该记录写于交接文档创建之前。现实际存在一个未跟踪文件，即交接文档自身。其余字段（HEAD、四份 `M`、diff stat、`diff --check`）与第一版记录一致。

已确认：**未 Commit、未 Push**。以下改动全部停留在工作区。

收工前复核（22:36）：上述五项输出与 22:12、22:24 两次记录**逐字相同**；`find` 检查确认仓库内**没有任何文件在 22:24 之后被修改**（除本交接文档自身的本次写入）。也就是说明日开机时若状态不变，可直接采信本节数值。

---

## 5. 当前规范文件状态（2026-12-11 22:36 复核，与 22:12 相同）

> 四份规范在 20:41–20:54 之后**未再被修改**：本轮整理交接文档期间没有对其写入任何字节，22:36 复核的 sha256 与 22:12 记录逐项相同。下文 §5.1–§5.4 的整改记录仍属第一轮成果，**不代表第二轮 13 条发现已被处理**。

| 文件 | 行数 | sha256（完整） |
|---|---:|---|
| `docs/MANIFEST.md` | 760 | `a10b59726dbd3fccd73ecdf366ff80242141a6e6888b794c342512ae785242fd` |
| `docs/POLICY.md` | 224 | `9db76afd073d182854564a0547d6839fb8264732ca9cb11028f4254a84030b40` |
| `docs/SPEC.md` | 795 | `56170f43e3a08e1beb6d85682ab1bb125bb48374ff93082a572e5f4e29bdabb3` |
| `docs/SPEC.zh-CN.md` | 795 | `c5ccf2ca0ec99d54aba0b311115f843f3ecfbda82c99e7655fc302e4e6f88e2c` |

四份文件均为**未提交修改**。以下逐项列出已完成调整；标注"待裁决"的项不得当作定稿。

### 5.1 `docs/MANIFEST.md`（760 行）

已完成（本会话内，含多轮修订）：

- §2.2 严格递增排序；重复 `p` 为无效清单；禁止一对多配对。
- §2.3 碰撞两层：采集可 fail-closed 为操作错误；比较遇碰撞 → `ambiguous`。
- §3.1 `s` 明确来自目录枚举；`obs` 仅表示内容读取失败，撤回 `p/t/s`。
- §3.3 新增"两条 entry 同一 `p`"无效条件；根哈希引用改指 §6.1–§6.2。
- §6.6 `record_digest` 定义（全字段、无排除、不入文档、不是保护）。
- §7 自引用基线改为采集拒绝、验证层无结论。
- §8/§8.1 完整性只能由验证者自采证据主张；v0.1.0 不得标 `established`。
- §9.2 `explicit`/`both` 归 T 类 `invariant_set_unsupported`，禁止同时发 `invalid_policy`。
- §10.2 差异/覆盖双维度；Evidence boundary 表（按尺寸 vs 按哈希 vs 按链接）；记录键与排序；示例。
- §10.3 四组合；"缺口不可被 Policy 豁免"；`max_coverage_gaps` 固定 0、无判定角色。
- §10.3.1 outcome 只由差异记录决定；非法组合清单；join 运行期失败=操作错误。
- §10.3.2 V/T/P 集合（`invariant_set*` 归 T）。
- §10.3.3 原因只收集一次、去重、不同条件各发 token、`coverage_gap` 为派生。
- §10.3.4 六步互斥、2/4/5 明确终止、DRIFT 可无原因。
- §10.4 PASS 前置 11 项；项 4 条件化；项 5/8/11 时间源；删原第 9 项。
- §11 示例按真实输入重算为 8 条原因；`baseline.record_digest{value,held_at}`。
- §11.1 两数组记录形状与 `null`。
- §11.2 排序唯一权威 + PASS/DRIFT/UNKNOWN 原因规则表。
- §11.3 五态 + 元数据依赖说明。
- §11.5 C/I 轴只比 `substantiated`。
- §12.1 harness 改为可满足形态（本地时钟、接受为前提、复用 scope）。
- §12.2.1–3 采集落盘语义、路径长度计量、期望读法。
- §12.3 fixture 表新增 `0.1.0 run` 列与其状态词义；F28 改为"未声明 C/I"。
- §12.4 F20/F22/F25/F16b 标不适用；新增 F20w/F22w 为**新测试**而非替代。

待裁决 / 未完成（不得写成定稿）：

- `CONTENT_CHANGED`（按尺寸）只证明尺寸不同，不证明内容不同；是否拆出独立 token 待用户/GPT 裁决。（Kimi P3-01 建议**不修改**，见 §8.1）
- `max_coverage_gaps` 保留但固定 0 属破坏性兼容变更；是否改 schema 标识待裁决。
- 是否新增"DRIFT 空原因"fixture（依赖可信 harness，0.1.0 不可跑）未决。

### 5.2 `docs/POLICY.md`（224 行）

已完成：

- §2 `max_coverage_gaps` 改为 integer，唯一合法值 `0`，非 0 使 policy 无效，不参与判定。
- §2 C/I 描述改为 `substantiated`；`require_quiescent` 需 substantiate；`require_recovery_point` 与 relevance 触发条件写明。
- §2 `time_source_outside_boundary_required` 说明"失败以自身 token 记录，不是无害限制"。
- §3 校验：`max_coverage_gaps` 必须是整数 0；新增 Compatibility note（破坏性变更、标识不变）。
- §4 默认策略说明：缺口阻断 PASS；字段固定 0。
- §5 绑定表：新增 Class 列；`invariant_set*` 归 T；缺口行改为"存在任一缺口即阻断 PASS"；`invalid_policy` 归 T 与理由；排序声明只引用 MANIFEST §11.2。
- §7 两个实例均改为 `"max_coverage_gaps": 0`。

待裁决：标识是否升级（当前保持 `apriv-policy/0.1`）。

### 5.3 `docs/SPEC.md`（795 行）

已完成（仅 2 处，加 1 处措辞）：

- L273 威胁表第 10 行：任何缺口阻断 PASS；缺口不改变 comparison outcome；无 Policy 可豁免。
- L345 §6.10：缺口处理由域规范固定，策略不能使缺口通过。
- L501 §9 第 7 步：改为"在适用时记录原因，否则记录没有适用原因"（与 PASS 空原因一致）。

### 5.4 `docs/SPEC.zh-CN.md`（795 行）

已完成（与英文对应的 3 处）：L273、L345、L501。语义与英文版一致；其余章节未改。

---

## 6. 当前已知技术风险

### 6.1 已验证的事实（代码与测试）

- 只支持 NTFS；非 NTFS、网络卷、UNC、设备路径在根打开阶段被拒绝（`fs_adapter.py` 根上下文；测试 `test_network_drive_roots_are_rejected` 等）。
- 重解析点只记录不跟随；junction/未知 tag 记为 `t=o` 并产生 unsupported 问题（`test_windows_junction_is_unsupported_and_not_followed`）。
- 根与祖先目录以不含 `FILE_SHARE_DELETE` 的句柄钉住，采集期间拒绝改名/删除。
- 文件内容与哈希使用**同一个已验证句柄**；枚举身份与打开身份必须一致（128 位 FileId + 卷序列号）。
- 文件内容哈希是"检查"不是"证明"：同尺寸原地覆写、元数据延迟更新可能不被检出（`fs_adapter.py` limitations 明列）。
- 逐对象稳定性检查不等于快照一致性；`obs` 只表示内容未读到。
- 采集层测试：145 passed、1 skipped（skip 为符号链接权限 `WinError 1314`）。

### 6.2 已发现但尚未修复的风险

- P0-1：物理空根若被设置重解析点，句柄钉住不能阻止该操作（`limitations` 明列）。
- P1-1：在扫描窗口内设置后又撤销的重解析点无法检测。
- 并发写入：持句柄期间仍可能被其他写句柄改内容；同尺寸改写可能不被检出。
- 忽略子树计数不做稳定性校验，且不受 root_hash 覆盖。
- 递归深度/内存、目录名重新解析的边界情形。

### 6.3 研究线结论（实验验证，但**未进入产品**）

- TPM 密钥不可导出 ≠ Agent 无法调用：同一 Windows 用户的任意进程可调用签名密钥。
- 自签 Authenticode：签名后篡改可被检测；同一用户可重新签名，签名不解决"谁签的"。
- 当前无已实现、可独立验证的基线完整性锚定机制；因此 `integrity` 在 v0.1.0 不能标 `established`（与 §8.1 一致）。
- DACL 检查只反映"当前时刻"写权限，不能证明自采集以来的持续保护；组权限/继承/所有权/特权无法完整核实。

### 6.4 尚待实验验证的架构方案（研究设想，未实现）

- VM/guest collector 隔离、独立服务账号 + Named Pipe 签名、外部 KMS/WORM 锚定。
- 这些只是方向；**不得**在文档或实现中描述为已具备的能力。

---

## 7. 审查材料状态与来源

### 7.1 已收到的材料

| 材料 | 载体 | 状态 |
|---|---|---|
| 第一版交接文档 | `docs/SESSION_HANDOFF_2026-12-11.md`（本文件前身，242 行） | 已读，内容并入本文件 |
| Kimi Stage 1 最终独立审查报告 | **仅存在于对话**（用户 2026-12-11 22:08 粘贴全文） | 已读全文；22:44 逐字外置为 `docs/reviews/kimi-stage1-final.md`（758 行），本文件 §8.1 只留索引 |
| 最终审查资料包 | `D:\dshworkspace\apriv-stage1-final-review` | 已核，见 7.3 |
| 四份规范当前文本 | `F:\APRIV\apriv\docs\` | 已核，见 §5 |

### 7.2 材料缺口（影响本轮可核实范围）

1. **Kimi 最终报告在磁盘上无生产者原件。** 全盘检索 `D:\dshworkspace`、`F:\APRIV`、用户下载/桌面/文档目录，均无该报告正文；资料包 `README.md` 明确写"工作区内不存在该报告的原始文件"。因此 `docs/reviews/kimi-stage1-final.md` 的转录是**唯一副本**，其保真度依赖粘贴过程，无法与原件逐字节比对。
2. **第一轮 Kimi 报告原文缺失。** 最终报告 §4 的 18 行回归表声称"以该原文为依据，而不是依据修订记录（revision-log）的转述"，但第一轮原文既不在本会话对话中，也不在磁盘。第一版交接文档 §7 记载：第一轮报告由用户粘贴、结论 FAIL、7 项 P1 / 8 项 P2。→ 回归表所列 CLOSED / PARTIALLY CLOSED 状态，DSH **无法复算**，只能核对"当前文档侧是否确有对应条文"。
3. **GPT 复核意见无书面原件。** 第一版 §7 记载的两轮 GPT 复核意见（R7、R8）系用户转述，未留存文本。
4. **外部是否分发过旧草稿 Policy 实例，无法从资料包证明。** 这影响 `max_coverage_gaps` 破坏性变更是否必须升级 schema 标识（见 §10 C-5）。

### 7.3 资料包复算结果（22:10 实测）

| 检查项 | 方法 | 结果 |
|---|---|---|
| 四份 `docs/` 副本与工作区一致 | `sha256sum` 逐文件比对 | 4/4 相同 |
| `baseline + stage1-full.diff = docs` | 复制 baseline 到空目录 → `git apply` → 比对 sha256 | `apply OK`，4/4 相同 |
| 行数 | `wc -l` | 760 / 224 / 795 / 795；baseline 528 / 213 / 795 / 795；`stage1-full.diff` 722；`stage1-compact.diff` 512；`README.md` 37；`revision-log.md` 21；`git-status.txt` 21 |
| 报告 §1.1 行数与首尾哈希 | 与实测对照 | 13 项全部一致（报告为截尾 4 位的哈希摘要） |
| 工作区 diff 与 `stage1-full.diff` | `git diff` 与包内文件对照 | 一致（`git diff --stat` 与 `git-status.txt` 同日记录相同） |

结论（事实）：资料包自洽、未截断；报告所声称的"审查基线明确、diff 完整"在其自述范围内成立。

### 7.4 报告文件完整性核对（22:44，外置后）

| 检查项 | 结果 |
|---|---|
| 文件位置与规模 | `docs/reviews/kimi-stage1-final.md`，758 行（来源说明 12 行 + 报告正文 746 行） |
| 覆盖的发现条数 | 13 条（P1×5、P2×5、P3×3），与报告 §3 一致 |
| 覆盖的报告章节 | §1–§12 全部 12 节，含 §4 的 18 行回归表与 §11 的 12 项整改清单 |
| 结尾原文 | 存在报告末句"本次仅进行只读审查，未修改任何文件，未提交 Git，也未启动阶段 2。" |
| 是否被我改写 | 否。`diff` 比对（新文件正文 vs 原附录切片 L714–L1459）**无差异**，仅额外加了 12 行来源与保真度说明 |
| 编码 | UTF-8 无 BOM（首字节非 `0xEF`） |

→ 明日若需核对审查依据，读该文件；本文件 §8.1 只是索引，§9 才是 DSH 的核对记录。

---

## 8. 四类记录分离

本节按用户要求分列四类内容，互不越界。**Kimi 的 FAIL 结论不等于 GPT 的最终判断**。

### 8.1 Kimi 原始审查发现（索引；原文见 `docs/reviews/kimi-stage1-final.md`）

> 本表是**索引**，不是转述版本。逐字引文、反例、可能后果与最小修正建议全部在外置原文 §3（P1-01…P3-03）。
> 报告总体结论：**FAIL**；P0 = 0，P1 = 5，P2 = 5，P3 = 3。**"是否成立"仍未决，待 GPT 复核。**

| 编号 | 级别 | 主张（取自原文标题） | 报告给出的位置 | 原文节 |
|---|---|---|---|---|
| P1-01 | P1 | SPEC 允许未设置 Policy 字段用 Schema 默认值，与 POLICY 必填校验冲突 | SPEC L359（中英）、POLICY §3 L85–95 | §3.2 |
| P1-02 | P1 | C/I 被定义为非全序，但 `meets min_control_level` / `meets min_isolation_level` 无可执行定义 | SPEC L294、L307；MANIFEST L490、L621；POLICY L65–66、L132–133 | §3.2 |
| P1-03 | P1 | 部分 §10.4 失败无 reason token，可能产生空原因 UNKNOWN 或被步 6 误判 PASS | MANIFEST L474、L484–496、L589–595；POLICY L123–137 | §3.2 |
| P1-04 | P1 | `time_source_outside_boundary_required:false` 的实际语义不唯一 | MANIFEST L488、L491、L494；POLICY L77、L127、L134；SPEC L581 | §3.2 |
| P1-05 | P1 | 链接读取失败的 `obs` 与必需 `lt` 冲突，合法覆盖缺口无法表示 | MANIFEST L99–103、L123–129、L387–404 | §3.2 |
| P2-01 | P2 | worked example 的 `integrity_arrangement` 与输入矛盾，`limitations` 为空 | MANIFEST L541、L551、L561；SPEC L275、L722 | §3.3 |
| P2-02 | P2 | strict 示例使用当前域不可满足的 `invariant_set:"both"` 且无警告 | POLICY L163–190；MANIFEST L329 | §3.3 |
| P2-03 | P2 | `hash_algorithms` 字段定义与验证规则不一致（空数组可通过校验） | POLICY L75、L91、L136 | §3.3 |
| P2-04 | P2 | SPEC conformance 未覆盖 null 原因、完整原因数组及第二记录数组 | SPEC L604（中英）；MANIFEST L589–595 | §3.3 |
| P2-05 | P2 | `s >= 0`、`p` 非空等基础值域未落入可执行校验 | MANIFEST L52–57、L95–103、L121–130 | §3.3 |
| P3-01 | P3 | `CONTENT_CHANGED` 同时承载尺寸与哈希证据，名称精度问题；报告建议**可不修改** | MANIFEST L379–408 | §3.4 |
| P3-02 | P3 | L15、L331 的 open questions 交叉引用误指 §14 | MANIFEST L15、L331 | §3.4 |
| P3-03 | P3 | 缺同路径双记录与可信 DRIFT 空原因的 fixture | MANIFEST §10.2、§11.2、§12.3 | §3.4 |

报告另有三张表，**只在外置原文**，本文件不复述：§4 第一轮回归表（18 行 = 13 CLOSED + 5 PARTIALLY CLOSED，已转为本文件 §12 台账）；§11 最小整改清单（5 项必修 + 7 项同轮）；§12 结论（不建议阶段 1 通过，整改后应再独立审查）。

本文件中属于 DSH 判断性内容、**不属于 Kimi 原文**的只有两处：§9 的 13 条依据核对（含 1 处行号偏差），以及 §9.2 的四点补强。
### 8.2 GPT 对审查发现的独立复核意见

**状态：尚未作出。** 本文件写作时，GPT 未对本报告的 13 条发现给出任何 accept / reject / defer 判断，也未给出优先级排序或验收结论。

历史记录（不得当作本轮复核）：

- 第一版交接文档 §7 记载：本会话此前收到两轮**用户转述**的 GPT 复核意见（R7：DRIFT 空原因与证据边界；R8：PASS 强约束与第二数组形状），据此完成整改。二者无书面原件，且**针对的是第一轮问题，不是本报告的 13 条发现**。
- `revision-log.md` 的 R7、R8 行同源，仍属转述记录。

因此：**本文件不包含任何 GPT 对 P1-01…P3-03 的裁决。** 凡涉及"是否成立""是否必修""优先级"的判断，一律标注「待 GPT 复核」。

### 8.3 DSH 自身的执行记录

本轮（第二版交接整理，2026-12-11 22:05–22:14）：

- 只读核对：`git rev-parse` / `git status --short` / `git diff --stat` / `git diff --check` / `wc -l` / `sha256sum` / `git apply`（在临时目录复算，用后删除）。
- 逐条核对 Kimi 报告的 13 条发现所引行号与引文（结果见 §9）。
- 全盘检索 Kimi 报告原件（`D:\dshworkspace`、`F:\APRIV`、`C:\Users\符零\{Downloads,Desktop,Documents}`），确认磁盘无该报告。
- 写入本文件（`docs/SESSION_HANDOFF_2026-12-11.md`，唯一被修改的文件）。
- **未做**：规范文本修改、代码/测试/conformance 修改、任何规范整改、Stage 2 启动、Commit、Push。

历史（第一版交接文档与 `revision-log.md` 记录，本会话未重跑）：

- R1–R8 八轮修订，累计改动 MANIFEST §2.2/§2.3/§3.x/§6.6/§7/§8/§9.2/§10.x/§11.x/§12.x、POLICY §0–§5 与 §7、SPEC 与 SPEC.zh-CN 各 3 处。
- 采集层测试：145 passed、1 skipped（`WinError 1314`）；测试不覆盖规范文本，也不覆盖 verify/compare/classify/policy/report 空壳。
- 资料包生成与复算：见 §7.3。

### 8.4 尚未作出最终决定的事项

| # | 事项 | 现状 | 待谁决定 |
|---|---|---|---|
| D-1 | 阶段 1 是否验收通过 | Kimi 报告为 FAIL；GPT 未复核 | GPT 复核 → 用户裁定 |
| D-2 | 5 项 P1 是否全部成立、是否必须整改 | DSH 已核对引文属实（§9）；未见 GPT 判断 | GPT |
| D-3 | 10 项 P2/P3 的取舍与批次划分 | Kimi 给出建议；未决 | GPT |
| D-4 | `CONTENT_CHANGED` 是否拆 token | 第一版列为待裁决；Kimi P3-01 建议不改 | 用户/GPT |
| D-5 | `max_coverage_gaps` 破坏性变更是否升级 schema 标识 | POLICY §3 已声明"标识不变"；Kimi 附加条件（若无 released instance 成立则可接受） | 用户/GPT（依赖外部事实，见 §7.2 缺口 4） |
| D-6 | 是否新增双记录 fixture、DRIFT 空原因 fixture | 未定；0.1.0 harness 不可跑可信 DRIFT | GPT |
| D-7 | SPEC conformance 是否扩到 null／完整数组／coverage_gaps（P2-04） | 未定 | GPT |
| D-8 | 整改后是否再次独立审查、由谁审 | Kimi 建议整改后再审；未定 | 用户 |
| D-9 | 是否进入阶段 2 | 明确禁止，直至阶段 1 验收 | 用户 |

### 8.5 用户下达的整改目标（2026-12-11 22:31 收工任务）

> 性质：这是**用户**对整改内容的要求，与 §8.1 的 Kimi 原文、§8.2 的 GPT 复核（尚未作出）并列，不得互相替代。下述"修复目标"是用户给的验收口径，不是已成文的规范条文。

| 编号 | 用户给的修复目标（摘要） | 与 Kimi 建议的差别（事实） |
|---|---|---|
| P1-01 | 实例字段全必填；已声明实例缺字段 → `invalid_policy`；只有整个 Policy 未声明才用 §4 默认实例；中英同步 | 一致 |
| P1-02 | 定义逐轴等级满足关系；**不允许**简单数字大小比较；**不允许**假定 C3 自动满足 C2、I2 自动满足 I1；须写明每级所需条件、证据与不可比较情形 | 比 Kimi 更严：Kimi 给了"包含序 / 矩阵"两条路线，用户先禁掉数字序并追加"不可比较情形" |
| P1-03 | **先逐项判断**属于 Schema/报告校验失败、T 类信任条件、还是 P 类 PASS 限制；**不得**为填满原因数组随意扩大 token 适用范围；确保合法 UNKNOWN 必有非空原因；确保不因缺 P token 而误 PASS；同步三份文档 | 比 Kimi 更严：Kimi 直接建议扩 `policy_provenance` 并新增 `policy_reference`/`time_source`；用户要求先分类再决定 |
| P1-04 | 统一 MANIFEST/POLICY/SPEC 解释；**分别**明确 freshness、quiescence 与其他排序结论的时间证据要求；不得保留两种都能成立的解释 | 一致（用户要求覆盖"其他排序结论"，Kimi 亦提及） |
| P1-05 | 定义链接目标读取失败的合法表示；不得伪造空串或虚构目标；明确投影、比较与 `coverage_gaps` 行为；同时澄清 `s` 只适用 regular file | 一致，并把"澄清 `s` 只适用 regular file"列为必做（Kimi 列为建议之一） |
| P2-01…P2-05 | 与 Kimi §3.3 的五条一一对应，见 §8.1 | 一致 |
| P3-01 | 命名精度问题，**本轮不要求强制修改** | 与 Kimi"可不修改"一致 |
| P3-02 | 两处 open questions 引用改为 §13 | 一致 |
| P3-03 | 本轮**只记录后续要求**；不得用当前 diagnostic harness 冒充可信 fixture | 与 Kimi 一致 |

用户同时规定的批次顺序与停止点见 §11；未获批准的具体设计选择见 §13。

## 9. DSH 对报告依据的逐条核对（22:09–22:13 实测）

核对方法：按报告给出的文件与行号定位，逐字比对引文；再检查该位置所属章节、同文件内相关条文是否支撑其主张。行号以当前工作区文件为准（sha256 见 §5，与报告 §1.1 一致，因此行号可比）。

### 9.1 汇总表

| 编号 | 报告位置 | 位置命中 | 引文逐字 | DSH 核对结论（事实层面） |
|---|---|---|---|---|
| P1-01 | SPEC 359 / zh 359 / POLICY 85–95 | 是 | 是 | 两版 SPEC L359 均有该句；POLICY §2 表中 20 个字段 Required 全为 `yes`，无逐字段默认值列；§3 L86 明文禁止就地默认化。冲突成立。 |
| P1-02 | SPEC 294、307；MANIFEST 490、621；POLICY 65–66、132–133 | **否（L307）** | 是 | 两段引文实际**同处 L294**；L307 为"只能声明描述被完全满足的最高级别"，属相关但非所引原文。`meets` 未定义、非全序，属实。位置需更正，论点不受影响。 |
| P1-03 | MANIFEST 474、484–496、589–595；POLICY 123–137 | 是 | 是 | 步 6（L474）、项 2（L485）、§11.2 规则表（L591–593）、POLICY 绑定表（L124）均如引文所述；`policy_provenance` 只覆盖 `allow_self_authored_pass:false`。token 缺口属实。 |
| P1-04 | MANIFEST 488、491、494；POLICY 77、127、134；SPEC 581 | 是 | 是 | 项 5/8 带条件，项 11 首句无条件，POLICY L77 与 SPEC L581 各自措辞不同。三方分歧属实。DSH 另见 9.3 补充。 |
| P1-05 | MANIFEST 99–103、123–129、387–404 | 是 | 是 | `lt` 对 `t=l` required（L101）；缺 required field 即 invalid（L124）；L404 明文"链接目标未读则无 lt"。矛盾属实。DSH 另见 9.3 补充。 |
| P2-01 | MANIFEST 541、551、561；SPEC 275、722 | 是 | 是（摘要） | L541 `protected_outside`、L551 `limitations: []`、L561 "no externally held expected reference" 三者并存；SPEC L275、L722 确要求强制披露。矛盾属实。 |
| P2-02 | POLICY 163–190；MANIFEST 329 | 是 | 是 | L184 `"invariant_set": "both"`；紧邻 §7 无任何警告；MANIFEST L329 明写此种情形"schema-valid but unsatisfiable"。属实。 |
| P2-03 | POLICY 75、91、136 | 是 | 是 | L75 唯一允许 `["sha256"]`；L91 仅"contains only"；L136 非含算法为 V 类。空数组歧义属实。 |
| P2-04 | SPEC 604 / zh 604；MANIFEST 589–595 | 是 | 是 | L604 恰为"same classification, the same result reason, and the same reported discrepancies"，未提数组、coverage_gaps、comparison；中文同位置同义。属实。 |
| P2-05 | MANIFEST 52–57、95–103、121–130 | 是 | 是（摘要） | `s` 仅 `integer`（L99）；`p` 仅 `string`（L97）；§3.3 清单无 `s>=0`、无 `p` 非空。属实。 |
| P3-01 | MANIFEST 379–408 | 是 | 是 | L379–380 尺寸与哈希两种来源共用 `CONTENT_CHANGED`；L402–403 已区分证据边界。报告本身判"可不修改"。属实。 |
| P3-02 | MANIFEST 15、331 | 是 | 是 | Open Questions 为 §13（L740），§14 为 Out of Scope（L756）；全文件仅 L15、L331 把 open questions 指向 §14（L5、L732 指向 `SPEC.md` §14.1/§14.3，属正确引用）。属实且完整。 |
| P3-03 | MANIFEST §10.2、§11.2、§12.3 | 是 | 是（摘要） | F01–F28（L669–L697）及 §12.4 新增 F20w/F22w 中，无"同路径尺寸差+缺口"独立 fixture，无"可信 DRIFT 空原因"fixture。属实。 |

**13 条发现中：12 条位置命中、引文逐字一致；1 条（P1-02）位置标注偏移。** 无一条引文与原文不符到改变主张的程度。

### 9.2 报告未覆盖、由 DSH 核对时发现的文本事实（仅记录，不裁决）

以下三点是对报告引用的**补强**，不是新指控；是否成立由 GPT 判定：

1. **P1-01 的强度可再高：** MANIFEST 也有同类表述。`SPEC.md` §11.2 L598 写"The handling of a manifest missing required fields: rejected, never completed by inference"——对 **manifest** 明令禁止推断补全，而对 **policy** L359 却允许"schema default applies"，两份文本对"缺失必填字段"的处理方向相反。报告只引了 POLICY 侧。
2. **P1-04 的冲突点比报告所指更直接：** `MANIFEST.md` L494 末句为"A local time source is never merely a limitation that permits PASS."。该句为无条件陈述，与 POLICY L77 "`If true`, timestamps taken inside ... cannot support ..." 的条件式直接抵触；即便 `required:false`，该句字面也禁止本地时间源支撑 PASS。报告引了项 11 首句，未引末句。
3. **P1-05 还可加一条依据：** §3.2 投影表（L109–L115）对 `t=l` 只给 `p、t、lt`，**没有** `t=l` 带 `obs` 的投影行（`t=f` 才有 `p,t,s,obs`）。因此链接+`obs` 不仅在 §3.3 非法，在投影层面也无定义。报告未引 §3.2。
4. **P1-03 的第三类（时间源结构）另有明文 MUST 无 token：** `SPEC.md` §11.1 L579 "The time source must be recorded as a structured object with four fields ... A record that states only the kind does not satisfy this requirement."——这是 MUST 级要求，但 V/T/P 三张 token 表（MANIFEST L585–L587）无对应项，与 P1-03 同源。报告未引 SPEC L579。

**DSH 未做的核对**：第一轮报告 18 行回归表的 CLOSED/PARTIALLY CLOSED 判定无法复算（原文缺失，见 §7.2 缺口 2）；GPT 两轮复核意见无法复算（无原件）。

---

## 10. 材料之间的冲突清单（并列，不裁决）

> 用户要求：存在冲突时明确列出，不得擅自选择其中一方。以下每条均标「待 GPT 复核」。

| # | 冲突内容 | 一方 | 另一方 | 状态 |
|---|---|---|---|---|
| C-1 | **第一轮问题数量。** `revision-log.md` R6 记为"Kimi 3.1 Pro 审查（7 P1 / 8 P2）"＝15 项；最终报告 §4 回归表列 **18 行**。差 3 项，且第一轮原文缺失 | revision-log R6、第一版交接文档 §7 | Kimi 最终报告 §4 | 待 GPT 复核 |
| C-2 | **P1-02 引文位置。** 报告把"declaring C3 does not establish that C2's conditions..." 标注在 `SPEC.md:307`（§6.7） | 报告 §3.2 P1-02 | 实测：该句在 `SPEC.md:294`（§6.6）；L307 是另一句 | 待 GPT 复核（位置错、论点不变） |
| C-3 | **交接状态。** 第一版写"Kimi 最终报告未收到、工作区无原件、不得引用为最终结果" | 第一版交接文档 §7 | 已收到并逐字外置（`docs/reviews/kimi-stage1-final.md`，22:44） | 已按事实更新；"无生产者原件"仍是未解事实 |
| C-4 | **`CONTENT_CHANGED` 拆分。** 第一版列为"待裁决" | 第一版 §5.1 待裁决项 | Kimi P3-01："可不修改／不建议强制重命名" | 待 GPT 复核（建议 ≠ 决定） |
| C-5 | **schema 标识是否升级。** POLICY §3 已声明"标识保持 `apriv-policy/0.1` 不变"并写入破坏性变更说明 | POLICY §3 L95（已成文） | Kimi §7："如果'无 released instance'不成立、外部已分发旧草稿实例，则应提升标识；资料包内无法独立证明外部分发情况" | 待 GPT 复核（依赖外部事实） |
| C-6 | **`result_reasons`/null 覆盖范围。** `revision-log.md` 开放项 2 记为"SPEC §11.3 的 'same result reason' 未显式覆盖 null" | revision-log 开放项 2 | Kimi P2-04 以 conformance 定义（SPEC L604）为对象提出同一问题，未单独引 §11.3 条文 | 待 GPT 复核（是否视为同一项） |
| C-7 | **P1-03 与 MANIFEST L496 的解读张力。** L496 写"Failing any one MUST NOT produce PASS. The result is UNKNOWN with **the named reason**."，"the named reason" 可被读作"已存在命名原因" | MANIFEST §10.4 L496（文档正文） | Kimi P1-03：至少三类失败并无命名原因，故该句的"the named reason"指称落空 | 待 GPT 复核（文本解释分歧，DSH 不裁决） |
| C-8 | **Plolicy 缺失字段的处理方向。** 对 manifest 明令"rejected, never completed by inference"（SPEC L598） | SPEC §11.2 L598 | SPEC §6.10 L359 对 policy 允许"schema default applies"；POLICY §3 L86 禁止就地默认化 | 待 GPT 复核（见 §9.2 第 1 点） |
| C-9 | **`docs/PROGRESS.md` 与现场不符。** 该文件记"HEAD `59dacd3`…已推送""未提交的只有 README 中英拆分"，并称 `conformance/` 有 empty-tree/empty-file 两个向量 | `docs/PROGRESS.md` L7–L8、L18 | 现场实测：HEAD `5d8a0fca`；四份 docs 未提交；`conformance/` 下只有 `expected-hashes.json`，无向量目录 | 待 GPT/用户复核：更新该文件，还是标其为过期记录（本轮不改） |

另有两处**不是冲突**但需并记的事实：

- 报告 §1.1 资料包行数与首尾哈希，DSH 13/13 复算一致（§7.3）；报告对材料完整性的自述成立。
- 报告 §9 称中英 SPEC"同步良好但语义问题同存"，DSH 抽查 L294、L307、L359、L579、L581、L604 六处中文镜像，均与英文同义——与该结论一致。

---

## 11. 明日执行计划

> 本节是**收工交接的核心**：明日第一个执行者只凭本节即可开工，不必回看对话。
> 顺序由用户 22:31 任务规定，不得自行调整；每批完成即停。

### 11.1 明日开机核对（只读，7 项，全部通过才准动手）

| # | 核对项 | 命令 | 本文件记录值（2026-12-11 22:36） | 不符时 |
|---|---|---|---|---|
| 1 | 仓库绝对路径与分支 | `git rev-parse --show-toplevel`；`git branch --show-current` | `F:\APRIV\apriv`；`main` | 停止，报告 |
| 2 | HEAD 与完整 Git 状态 | `git rev-parse HEAD`；`git status --porcelain=v1` | `5d8a0fca1b43c94f074585871179d2e8b2ddb713`；四份 ` M` + `?? docs/SESSION_HANDOFF_2026-12-11.md` | 停止，查清来源 |
| 3 | 四份规范哈希与行数 | `wc -l docs/{MANIFEST,POLICY,SPEC,SPEC.zh-CN}.md`；`sha256sum` | 760/224/795/795；`a10b5972…5242fd`／`9db76afd…030b40`／`56170f43…bdabb3`／`c5ccf2ca…f88e2c` | 说明规范被改过，先定位改动 |
| 4 | 未提交 diff 与空白错误 | `git diff --stat`；`git diff --check` | 4 files / 343 insertions / 100 deletions；`--check` 无输出 | 停止，报告 diff |
| 5 | 交接文档是否仍未跟踪 | `git status --porcelain docs/SESSION_HANDOFF_2026-12-11.md` | `?? docs/SESSION_HANDOFF_2026-12-11.md` | 若变成 `A`/`M` → 说明有人提交或暂存，先查清 |
| 6 | 第二轮报告是否完整且已外置 | `wc -l docs/reviews/kimi-stage1-final.md`（应 758）；`grep -c "^#### P[123]-0"`（应 13）；`grep -c "本次仅进行只读审查"`（应 1）；再看本文件 §8.1 是否为索引表 | 758 / 13 / 1 | 文件缺失或被改 → 重新获取原件，不得凭 §8.1 索引复述结论 |
| 7 | 是否存在今日之后的新增/修改 | `find . -path ./.git -prune -o -path ./.venv -prune -o -type f -newermt "2026-12-11 22:36" -print` | 空输出（22:24 后无任何文件变动） | 有输出 → 列清单，逐项说明后再开工 |

**第 1 项任务：核对，不写代码。** 七项全绿之前不得打开任何规范文件做编辑。

### 11.2 三批次执行顺序与范围

| 批次 | 条目 | 允许修改的文件（且仅这些区域） | 明确禁止 | 完成条件 |
|---|---|---|---|---|
| **第一批：核心语义** | P1-01、P1-02、P1-04 | `SPEC.md` / `SPEC.zh-CN.md` L359（P1-01）；`SPEC.md` §6.6–§6.9 与 `POLICY.md` §2 `min_control_level`／`min_isolation_level`（P1-02）；`MANIFEST.md` §10.4 项 5/8/11 + `POLICY.md` §2 `time_source_outside_boundary_required` + `SPEC.md` §11.1（P1-04） | 改 `src`/`tests`/`conformance`；动其他章节；commit/push | 三问可唯一执行：缺失字段→`invalid_policy`；C3 是否满足 min C2 有明文答案；`false` 下本地时间源有唯一结论 |
| **第二批：原因分类与数据模型** | P1-03、P1-05 | `MANIFEST.md` §10.3.2（token 表）、§10.4、§11.2、§11.5；`POLICY.md` §5 绑定表；`SPEC.md` §9 步 7 若涉及；P1-05：`MANIFEST.md` §3.1、§3.2 投影表、§3.3、§10.2 | 同上；**不得**为填数组随意扩 token（用户明令） | 每类失败都有归属（Schema/报告校验 · T · P）；合法 UNKNOWN 原因非空；链接+`obs` 有合法表示且不伪造目标 |
| **第三批：非核心规范修订** | P2-01…P2-05、P3-02 | `MANIFEST.md` §11 示例（P2-01）、§3.3 + §2.1（P2-05）；`POLICY.md` §3 `hash_algorithms`（P2-03）、§7 strict 实例（P2-02）；`SPEC.md`/`SPEC.zh-CN.md` §11.3 L604（P2-04）；`MANIFEST.md` L15、L331（P3-02） | 同上；P3-01 **不在本批**（用户明令本轮不强制） | 五条 P2 逐条落地；两处引用指向 §13；示例内部自洽 |

每批的条目定义与验收口径见 §8.5（用户目标）与 §8.1（Kimi 原文索引，逐字原文在 `docs/reviews/kimi-stage1-final.md` §3）；两处若措辞不同，以 §8.5 为准，且不得降低 §8.1/原文的要求。

### 11.3 每批开工前置：必须先拿到 GPT 的裁定

以下三点是**设计选择**，不是执行细节；未裁定不得动笔，也不得由 DSH 二选一：

1. **P1-02 的形态**：采用"逐级包含序"还是"逐轴 `satisfies(min, substantiated)` 矩阵"？两者都要能回答 C3 vs min C2、I2 vs min I1，并写明不可比较情形。
2. **P1-03 的归类**：三类失败各自归为 Schema/报告校验失败、T 类信任条件、还是 P 类 PASS 限制？是否新增 `policy_reference`、`time_source` token（Kimi 建议，用户要求先分类）。
3. **P1-04 的方向**：`false` 是"允许内部时间源支撑结论但须披露非独立性"，还是"内部时间源永不能支撑排序结论、`false` 只是放宽其他要求"？二者不可并存。

其余条目（P1-01、P1-05、P2、P3-02）目标已足够明确，可在批次内直接执行。

### 11.4 每批自检清单（逐项打勾后才可提交）

- [ ] 改动只落在该批"允许修改"列出的文件与区域；`git status --short` 仍只有四份 `M` + 交接文档 `??`，无新增文件。
- [ ] `git diff --check` 无输出。
- [ ] 中英成对改动的位置与行号已成对记录（否则中文版可能落后）。
- [ ] 改动前后 `wc -l` 与 `sha256sum` 已对比留档。
- [ ] 未改动 `docs/reviews/kimi-stage1-final.md`、未改动 §8.1 索引表。
- [ ] 未 Commit、未 Push、未暂存。
- [ ] 本批未关闭的问题仍在 §12 台账中保持 open，未被标成已解决。
- [ ] 已写出"文件:行号 → 改了什么 → 对应哪条发现"的改动清单。

### 11.5 停止点与移交

- 每批完成 → **立即停止**，提交：改动清单 + §11.4 自检结果 + 本批引出的新问题（若有）。
- 等 GPT 审查 + 用户批准，才可开下一批。**不得连跑三批。**
- 三批全部完成并通过复审后，才谈阶段 1 验收；验收本身不在 DSH 权限内。

### 11.6 当前待处理事项

- **阻塞项**：GPT 尚未复核 13 条发现与 FAIL 结论；§11.3 的三个设计选择未裁定。
- **材料项**：Kimi 报告无生产者原件（`docs/reviews/kimi-stage1-final.md` 为唯一副本，758 行）；第一轮报告原文缺失；GPT 两轮复核意见无原件。
- **技术项**：§8.1 的 P1×5、P2×5、P3×3，以及 §9.2 记录的四点补强；`conformance/` 目前只有 `expected-hashes.json`，**没有可执行 fixture 向量目录**，P3-03 与 P2-05 的 vector 落地需另立任务。
- **文档项**：`docs/SESSION_HANDOFF_2026-12-11.md` 仍为**未跟踪**状态；是否纳入 Git 由用户决定，本轮不执行。
- **陈旧材料**：`docs/PROGRESS.md` 记录的 HEAD（`59dacd3`）与工作区状态已与现场不符，见 §10 C-9；明日不要据它判断状态。

---

## 12. 已关闭事项台账

> 用途：**防止回退**。第一轮已关闭的事项不因第二轮出现新问题而重新标为未解决；任何人在整改时试图回退这些结论，必须先过 GPT。
> 依据：Kimi 报告 §4 回归表（18 行 = 13 CLOSED + 5 PARTIALLY CLOSED）。用户 22:31 任务列出的"必须保留的已关闭事项"共 12 条，是把 Kimi 的"路径编码与 NTFS F25"与"F28"合并计为一项；下表按 Kimi 原文 13 行展开，并在备注列注明与第二轮的关系。

| # | 已关闭事项 | 第一轮判定 | 当前证据位置（DSH 已核对） | 与第二轮的关系 |
|---:|---|---|---|---|
| 1 | 差异与覆盖缺口分离 | CLOSED | `MANIFEST.md` §10.2 L375–408、§10.3 L410–421、§11.1 L569–575 | 不动。P1-05 只改链接 `obs/lt` 数据模型，不触碰双数组分离 |
| 2 | 原因收集时序与步骤终止 | CLOSED | §10.3.3 L455–463、§10.3.4 L465–474 | 不动。P1-03 是补 token 归属，不改六步时序 |
| 3 | `max_coverage_gaps` 固定为 0 | CLOSED | §10.3 L419、`POLICY.md` §2 L67、§3 L89 | 不动。C-5 争的是 schema 标识，不是阈值回退 |
| 4 | 同路径双记录 | CLOSED | §10.2 L392 | 不动。P3-03 只指出缺 fixture |
| 5 | unsupported invariant set 分类 | CLOSED | §9.2 L326–331、§10.3.2 L439–447、`POLICY.md` §5 L130–131 | 不动。P2-02 只改 §7 示例措辞 |
| 6 | 重复路径拒绝 | CLOSED | §2.2 L61、§3.3 L128 | 不动 |
| 7 | join 操作失败不产生伪造 verdict | CLOSED | §10.3.1 L423–437、步 3 L471 | 不动 |
| 8 | Recovery point 与 relevance | CLOSED | §10.4 项 4 L487、`POLICY.md` §2 L70、§5 L126 | 不动 |
| 9 | declared / substantiated 区分 | CLOSED | `POLICY.md` §2 L65–66、`MANIFEST.md` §10.4 L490、§11.5 L621 | **不得回退**；但"等级如何满足最低值"另立 P1-02（Kimi 行内已注明） |
| 10 | 路径编码与 NTFS F25 | CLOSED | §2.1 L52–57、§12.3 F25 L694、§12.4 说明 L720 | 不动 |
| 11 | F28 未声明 C/I | CLOSED | §12.3 F28 L697 | 不动 |
| 12 | `record_digest` 自引用与保护边界 | CLOSED | §6.6 L261–270、§11 L565、§11.3 L611 | 不动 |
| 13 | `diagnostic_only` 顶层语义 | CLOSED | §10.3.2、§11.1 L575 | 不动 |

**部分关闭（5 项）及其第二轮对应问题**：

| 事项 | 第一轮判定 | 已关闭的部分 | 仍未关闭的部分 → 第二轮编号 |
|---|---|---|---|
| time source 规则 | PARTIALLY CLOSED | 外部时间源为必填时的 freshness/quiescence token 已补齐 | 结构化时间源无 token → P1-03；`false` 语义冲突 → P1-04 |
| 空原因数组及 token 去重 | PARTIALLY CLOSED | 去重规则、PASS/DRIFT/UNKNOWN 三行规则表已明确 | 未映射的失败仍可破坏"UNKNOWN 非空" → P1-03 |
| 示例报告完整原因集合 | PARTIALLY CLOSED | 原因数组与主原因已重算（8 条） | arrangement 与输入矛盾、`limitations` 为空 → P2-01 |
| 交叉引用 | PARTIALLY CLOSED | root hash、§8.1 引用已修 | L15、L331 仍误指 §14 → P3-02 |
| 新增边界 vectors 建议 | PARTIALLY CLOSED | F28、F25 已修订 | 双记录 / 可信 DRIFT 空原因仍无 fixture → P3-03 |

**未改判**：Kimi 未把任何第一轮有效发现改判为 `INVALID FINDING`；本台账也不新增此类改判。

---

## 13. 尚未取得用户批准的事项

> 下列事项在 22:31 任务中**未被批准**，明日不得自行决定。

| # | 事项 | 为什么需要批准 | 现状 |
|---|---|---|---|
| A-1 | P1-02 的形态：逐级包含序 vs `satisfies` 矩阵 | 决定 C/I 判定是否可唯一执行，改法影响 §6.6–§6.9、§10.4、§11.5、POLICY §2/§5 | 未裁定 |
| A-2 | P1-03 的归类与是否新增 `policy_reference`、`time_source` token | 用户明令"先逐项判断、不得随意扩 token"；新增 token 影响 §10.3.2、§11.2、POLICY §5 三处绑定 | 未裁定 |
| A-3 | P1-04 的方向：`false` 允许内部源（须披露）vs 内部源永不能支撑排序结论 | 两种解释不得并存；影响 POLICY 字段语义、SPEC §11.1、§7 self-check 实例 | 未裁定 |
| A-4 | 具体条文措辞（各批改写文本） | 用户只给目标，未给文本 | 未批 |
| A-5 | 是否将本交接文档纳入 Git（`git add`） | 涉及提交动作，用户保留 | 未批 |
| A-6 | `docs/PROGRESS.md` 是否更新（C-9） | 属交接文档以外的文件 | 未批 |
| A-7 | 整改后第二次独立审查由谁执行 | 审查者不得是执行整改的一方；人手未定 | 未定 |
| A-8 | 阶段 1 是否验收 | 用户保留最终验收权 | 未批 |
| A-9 | 是否进入阶段 2 | **明确禁止**，直至阶段 1 验收 | 禁止 |

---

## 14. 下一会话的工作纪律

- 每个任务先标注：当前阶段、当前子任务、允许范围、是否允许推进。
- 严格遵守阶段 0–6 顺序；阶段 1 未验收不得进入阶段 2。
- 不在一个阶段混入后续阶段的实现工作。
- 先核对状态，再下达任务；历史 HEAD 不能代替现场核对。
- 先独立审查，再决定整改；不得把单模型判断写成"独立审查通过"。
- 用户保留设计、验收、Commit、Push 的最终决定权。
- 未经授权不得 Commit / Push / 重置 / 清理工作区。
- 事实、推断、建议必须分开标注；不得为让用户满意而掩盖技术问题。
- 报告类文档必须能由第三方复算（做法：`baseline + diff = 当前版本`，资料包在 `D:\dshworkspace\apriv-stage1-final-review`）。
- 引用外部审查结论时，必须区分"审查者原文""复核者意见""执行者记录"，不得互相代入。
- **分批执行，一批一停。** 不得把三批合并成一次改完；每批结束必须交清单与自检，等审查。
- **设计选择不得由执行者代决。** §13 的 A-1…A-3 未裁定前，相关条目一律不得动笔。
- **回退已关闭结论要过审。** 整改时若发现必须推翻 §12 台账中的某条，先停手报告，不得顺手改掉。

---

## 15. 本文件规模与仓库文件清单（2026-12-11 22:46）

| 文件 | 行数 | 状态 | 说明 |
|---|---:|---|---|
| `docs/SESSION_HANDOFF_2026-12-11.md` | 671 | 未跟踪（`??`） | 本文件，第三版收工交接 |
| `docs/reviews/kimi-stage1-final.md` | 758 | 未跟踪（`??`） | Kimi 报告逐字外置；12 行来源说明 + 746 行正文 |
| `docs/MANIFEST.md` | 760 | 未提交（` M`） | 第一轮已改完，第二轮未动 |
| `docs/POLICY.md` | 224 | 未提交（` M`） | 同上 |
| `docs/SPEC.md` | 795 | 未提交（` M`） | 同上（仅 3 处） |
| `docs/SPEC.zh-CN.md` | 795 | 未提交（` M`） | 同上（仅 3 处） |
| `docs/PROGRESS.md` | 39 | 已跟踪、无改动 | **内容已过期**，见 C-9 |
| `conformance/` | — | 已跟踪 | 只有 `expected-hashes.json`，无向量目录 |
| `src/apriv/` | — | 已跟踪、无改动 | 采集端 6 个模块 + 5 个空壳 |

---

## 16. 收工结论（一句话版）

- **今天做完**：第一轮规范修订（R1–R8）＋ Kimi 报告全文外置归档（`docs/reviews/`）＋13 条依据逐条核对＋冲突清单 C-1…C-9＋三批次明日计划＋已关闭台账＋未批准清单。
- **今天没做**：第二轮任何整改（13 条全部 open）、任何代码/测试/conformance 改动、Commit、Push、阶段 2。
- **明日第一件事**：按 §11.1 的七项开机核对，**核对完才准动手**；随后等 GPT 对 §13 A-1…A-3 裁定，从第一批（P1-01、P1-02、P1-04）开始。
- **最大风险**：P1-03 的 token 归类若被草率处理（为填数组而扩 token），会引入新的跨文档不一致；P1-02/P1-04 若被"数字序"或"两种解释并存"糊过去，第二轮审查会再判 FAIL。

---

## 附录：本会话可复用的外部材料

- 资料包：`D:\dshworkspace\apriv-stage1-final-review`（四份当前文档副本、HEAD 基线副本、完整 diff、`git-status.txt`、`revision-log.md`、`README.md`）。该包是 22:00 前的快照；**不含**本交接文档，也**不含** Kimi 报告正文。
- Kimi 最终审查报告：**无生产者原件**；逐字外置副本见 `docs/reviews/kimi-stage1-final.md`（来源=2026-12-11 22:08 对话粘贴）。
- 早期评审包：`D:\dshworkspace\apriv-stage1-review`（18:26 版本，705 行 MANIFEST / 218 行 POLICY，已被最终包取代，仅作历史）。

---

## 附录 A：Kimi 最终独立审查报告（已外置）

> 原文 746 行，已迁至 [docs/reviews/kimi-stage1-final.md](reviews/kimi-stage1-final.md)，逐字未改（原 L714–L1459 切出）。

- **为什么外置**：审查依据必须能被第三方逐字核对，但那 746 行属于"审查输入"，与"明天怎么做"无关；`docs/reviews/` 正是 `PROGRESS.md` 给审查材料留的位置（此前为空目录）。
- **完整性核对（22:44）**：13 条发现、§4 的 18 行回归表、§11 的 12 项清单、末句"本次仅进行只读审查…"均在；迁移方式是逐行切片，未重排、未改写。
- **失效处理**：若该文件缺失或被改，先重新获取原件，**不得**凭本文件 §8.1 的索引表复述审查结论。
## 附录 B：本轮核对命令与关键输出

均在 `F:\APRIV\apriv` 或资料包目录执行；`bash`（host sandbox，`danger-full-access`）。

```bash
cd "F:/APRIV/apriv" && git rev-parse HEAD && git status --porcelain=v1 && git branch --show-current
# 5d8a0fca1b43c94f074585871179d2e8b2ddb713
#  M docs/MANIFEST.md
#  M docs/POLICY.md
#  M docs/SPEC.md
#  M docs/SPEC.zh-CN.md
# ?? docs/SESSION_HANDOFF_2026-12-11.md
# main

git diff --stat && git diff --check
# 4 files changed, 343 insertions(+), 100 deletions(-)；--check 无输出，退出码 0

wc -l docs/MANIFEST.md docs/POLICY.md docs/SPEC.md docs/SPEC.zh-CN.md
# 760 224 795 795

sha256sum docs/*.md
# MANIFEST a10b5972…5242fd / POLICY 9db76afd…030b40 / SPEC 56170f43…bdabb3 / zh c5ccf2ca…f88e2c

cd "D:/dshworkspace/apriv-stage1-final-review"
wc -l baseline/*.md stage1-full.diff stage1-compact.diff README.md revision-log.md git-status.txt
# 528 213 795 795 / 722 / 512 / 37 / 21 / 21
sha256sum stage1-full.diff stage1-compact.diff
# FC67A35B…295A / 2D90ABDE…F02B（与报告 §1.1 一致）
```

`baseline + diff = docs` 复算（在 `D:/dshworkspace/aiwork/.handoff-verify` 临时目录，用后 `rm -rf` 删除）：

```bash
mkdir -p "$W/docs"; cp "…/baseline/"*.md "$W/docs/"; cd "$W"
git apply "…/stage1-full.diff"          # apply OK
sha256sum docs/*.md                     # 4/4 与 F:/APRIV/apriv/docs/ 相同
```

核对过的锚点行（文件:行号）：`SPEC.md` 294、307、359、579、581、598、604、722；`SPEC.zh-CN.md` 294、307、359、581、604；`MANIFEST.md` 15、52–57、95–103、111–115、121–130、329、331、379–408、469–496、505–561、585–597、619–621、669–697、740、756；`POLICY.md` 56–77、85–95、121–139、163–190、200–215。
