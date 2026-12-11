# APRIV Stage 1 最终独立规范审查报告（Kimi）

> **归属**：审查者为 Kimi；本文件是"审查输入 + 审查结论"，**不是**"审查通过"证据。GPT 的独立复核**尚未作出**（见 `docs/SESSION_HANDOFF_2026-12-11.md` §8.2）。
>
> **来源与保真度**：原始交付形式是用户在 2026-12-11 22:08 粘贴到会话中的文本，**磁盘上不存在生产者导出的原件**。本文件于 2026-12-11 22:44 由 DSH 从交接文档附录 A 逐行切出（原 L714–L1459，746 行），**未做改写、删节或补注**；报告内部的一级标题与章节编号 §1–§12 保持原样，供第三方按原文核对。
>
> **核对锚点**：13 条发现（P1×5、P2×5、P3×3）；§4 回归表 18 行；§11 整改清单 12 项；末句"本次仅进行只读审查，未修改任何文件，未提交 Git，也未启动阶段 2。"
>
> **用法**：需要判断"某条发现到底说了什么"时读本文件；需要看"DSH 核对了什么、何处与原文有偏差"时读交接文档 §9。

---

# APRIV Stage 1 最终独立规范审查报告

## 1. 审查范围与资料完整性

### 1.1 实际审查材料

资料目录：`D:\dshworkspace\apriv-stage1-final-review`

| 材料 | 实际读取/验证情况 | 行数 | SHA-256（首尾） |
|---|---|---:|---|
| `docs/MANIFEST.md` | 完整阅读 | 760 | `A10B5972…5242FD` |
| `docs/POLICY.md` | 完整阅读 | 224 | `9DB76AFD…30B40` |
| `docs/SPEC.md` | 完整阅读 | 795 | `56170F43…ABB3` |
| `docs/SPEC.zh-CN.md` | 完整阅读 | 795 | `C5CCF2CA…8E2C` |
| `baseline/MANIFEST.md` | 用于基线与 diff 复算 | 528 | `99E21E8E…0C64` |
| `baseline/POLICY.md` | 用于基线与 diff 复算 | 213 | `9EC08291…2428` |
| `baseline/SPEC.md` | 用于基线与 diff 复算 | 795 | `BEC0EF72…CF43` |
| `baseline/SPEC.zh-CN.md` | 用于基线与 diff 复算 | 795 | `637150D3…58DA3` |
| `stage1-full.diff` | 完整阅读并复算 | 722 | `FC67A35B…295A` |
| `stage1-compact.diff` | 应用结果复算 | 512 | `2D90ABDE…F02B` |
| `README.md` | 完整阅读 | 37 | — |
| `revision-log.md` | 完整阅读 | 21 | — |
| `git-status.txt` | 完整阅读 | 21 | — |

### 1.2 完整性验证结果

已独立确认：

- HEAD 为 `5d8a0fca1b43c94f074585871179d2e8b2ddb713`。
- 工作区只有四份 docs 文档处于修改状态。
- 四份评审包当前文档与工作区文件逐字节一致。
- 工作区实际 diff 与 `stage1-full.diff` 一致。
- `baseline + stage1-full.diff = docs`：四份均为 true。
- `baseline + stage1-compact.diff = docs`：四份均为 true。
- `git diff --check` 无错误输出。
- 四份当前文档均无 UTF-8 BOM。

因此，**审查基线明确，diff 完整，没有发现材料截断。**

第一轮报告没有作为文件随包提供，但其原文保留在当前对话中；回归表以该原文为依据，而不是依据修订记录的转述。

---

## 2. 总体审查结论

**FAIL**

没有发现需要单独定为 P0 的问题，但存在 **5 项 P1**，其中前 4 项能够直接影响 PASS、UNKNOWN 或信任等级的判定：

1. SPEC 允许缺失 Policy 字段使用默认值，与 POLICY 的必填校验直接冲突。
2. C/I 被定义为"非全序"，但 `min_control_level` / `min_isolation_level` 没有可执行的"满足最低等级"规则。
3. 部分 §10.4 失败条件没有 reason token，可能产生空原因 UNKNOWN，或被步骤 6 错误判为 PASS。
4. `time_source_outside_boundary_required:false` 时，MANIFEST、POLICY、SPEC 对本地时间源是否可支持 freshness/quiescence 仍有不同规则。
5. 符号链接的 `obs` 与必需 `lt` 约束冲突，规范定义的链接覆盖缺口输入无法形成合法 Manifest。

第一轮大部分问题已经关闭，但上述新问题及少量遗留项使核心判定尚未达到可唯一执行、可跨实现复算的状态。

---

## 3. P0/P1/P2/P3 问题清单

### 3.1 P0

无。

---

### 3.2 P1 问题

#### P1-01：SPEC 的"未设置字段使用 Schema 默认值"与 POLICY 的必填校验直接冲突

- **严重等级：** P1
- **位置：**
  - `docs/SPEC.md:359`，§6.10
  - `docs/SPEC.zh-CN.md:359`
  - `docs/POLICY.md:85–95`，§3
- **准确原文：**
  - SPEC：`Where the policy leaves a field unset, the schema default applies`
  - POLICY：`Every required field is present. A missing field is an invalid policy; it must not be defaulted in place.`
- **问题解释：**  
  POLICY §2 的所有字段均为 required，且没有定义逐字段默认值；只有"未声明 Policy 时使用整个默认实例"的规则。SPEC 却允许字段缺失后应用所谓 Schema default。
- **反例：**
  ```json
  {
    "schema": "apriv-policy/0.1",
    "policy_id": "x",
    "version": "0.1.0"
    // 其余字段缺失
  }
  ```
  按 POLICY：`invalid_policy`，T 类，UNKNOWN。  
  按 SPEC：实现可能尝试填默认值，但规范并未给出逐字段默认值，无法确定应填什么。
- **可能后果：**
  - 不同实现产生不同 verdict 和原因集合；
  - 实现若自行选择宽松默认值，可能绕过完整性、quiescence 或 C/I 要求；
  - 中英文 SPEC 会同步放大这一错误。
- **最小修正建议：**  
  删除 SPEC 中英文版第 359 行的逐字段默认规则，改为：
  - 所有实例字段均必填，缺失即为 `invalid_policy`；
  - 只有整个 Policy 未声明时，才使用 POLICY §4 的默认实例，并在报告中记录。

---

#### P1-02：C/I"非全序"与最低等级比较没有定义，substantiated C3 是否满足 min C2 无法确定

- **严重等级：** P1
- **位置：**
  - `docs/SPEC.md:294`，§6.6
  - `docs/SPEC.md:307`，§6.7
  - `docs/MANIFEST.md:490、621`
  - `docs/POLICY.md:65–66、132–133`
- **准确原文：**
  - SPEC：`The C and I levels are arrangements, not a total order.`
  - SPEC：`declaring C3 does not establish that C2's conditions were evaluated or satisfied`
  - MANIFEST：`substantiated control level meets min_control_level`
- **问题解释：**  
  规范已经正确区分 declared 与 substantiated，但没有定义 substantiated level 的 `meets` 运算。尤其明确指出 C3 不证明 C2 的条件已经满足，因此不能简单使用 `C3 >= C2`。
- **反例：**
  ```text
  min_control_level = C2
  substantiated = C3
  有外部控制方证据，但没有 C2 所需 Host lifecycle/coordination 证据
  ```
  - 数字序解释：C3 满足 C2，可继续 PASS。
  - 按 §6.6 的条件解释：C2 未建立，应产生 `control_level`、UNKNOWN。
  
  I2 与 I1 也存在相同问题。
- **可能后果：**  
  同一证据在一个实现中 PASS，在另一个实现中 UNKNOWN；最低信任门槛无法跨实现复算。
- **最小修正建议：**
  - 若各等级确实可包含：明确每一级包含哪些较低级条件，并定义数值或集合序；
  - 若各等级不可包含：定义逐轴的 `satisfies(min, substantiated)` 矩阵，或者要求报告分别 substantiate 被接受的等级条件；
  - 消除"highest level"与"not a total order"之间的表述冲突。

---

#### P1-03：部分 PASS 前置条件没有对应 reason token，步骤 6 可能错误 PASS 或产生空原因 UNKNOWN

- **严重等级：** P1
- **位置：**
  - `docs/MANIFEST.md:474`，§10.3.4 步骤 6
  - `docs/MANIFEST.md:484–496`，§10.4
  - `docs/MANIFEST.md:589–595`，§11.2
  - `docs/POLICY.md:123–137`，§5
- **准确原文：**
  - MANIFEST §10.4 item 2：self-authored PASS 被允许时还要求 limitation disclosed；
  - POLICY §5：只有 `allow_self_authored_pass:false` 才映射 `policy_provenance`；
  - MANIFEST 步骤 6：`any P-class reason makes result UNKNOWN; if none applies, result is PASS`；
  - MANIFEST §11.2：UNKNOWN 必须非空。
- **问题解释：**  
  至少有三类 §10.4 失败没有完整映射到 V/T/P token：
  1. `allow_self_authored_pass:true`，但缺少要求的 limitation disclosure；
  2. Policy 实例有效，但 `fields_relied_on` 缺失或为空；
  3. time source 未按 kind/identity/resolution/deviation 结构化，而 freshness/quiescence 又不适用。
- **反例：**
  ```text
  author_relation = evaluated_party
  allow_self_authored_pass = true
  report 未披露 self-authored limitation
  comparison = MATCH，无差异、无缺口
  其他条件均满足
  ```
  MANIFEST §10.4 item 2 失败，禁止 PASS；但 POLICY 的 `policy_provenance` 条件不成立，没有 P token。
  
  此时只有两种错误结果可选：
  - 机械执行步骤 6：无 P → PASS；
  - 执行 item 2：UNKNOWN，但 `result_reasons` 可能为空，违反 §11.2。
- **可能后果：**  
  直接破坏"UNKNOWN 必须非空"的全称规则，并可能使未满足强制披露条件的报告获得 PASS。
- **最小修正建议：**
  - 为所有 §10.4 失败建立一一对应的 token 映射；
  - 可扩展 `policy_provenance` 覆盖披露缺失，新增 `policy_reference` 覆盖引用字段缺失，新增 `time_source` 覆盖时间源结构无效；
  - 同步 MANIFEST §10.3.2、§11.2 和 POLICY §5；
  - 添加反例 fixture，断言 UNKNOWN 非空且 `result_reason == result_reasons[0]`。

---

#### P1-04：`time_source_outside_boundary_required:false` 的实际语义仍不唯一

- **严重等级：** P1
- **位置：**
  - `docs/MANIFEST.md:488、491、494`，§10.4 items 5、8、11
  - `docs/POLICY.md:77、127、134`
  - `docs/SPEC.md:581`
- **准确原文：**
  - items 5、8：只有在 Policy 要求外部时间源时，内部时间源才使 freshness/quiescence 失败；
  - item 11：`Every other ordering-dependent conclusion is supported by a source outside ... or the condition ... fails`；
  - POLICY：仅规定 `If true` 时内部时间源不能支持排序结论。
- **问题解释：**  
  item 11 没有重复"当 Policy 要求外部时间源时"的限制，能够被解释为无论该字段为何值，freshness/quiescence 都必须使用外部时间源。
- **反例：**
  ```text
  time_source_outside_boundary_required = false
  freshness_window_seconds = 60
  time_source = local
  本地时间显示 baseline 在窗口内
  其他 PASS 条件满足
  ```
  - POLICY §5：内部时间源导致 freshness 失败的条件不成立；
  - MANIFEST item 11 的一种字面阅读： freshness 没有外部时间源支持，失败为 UNKNOWN；
  - SPEC §11.1 又强调内部时间源不能独立建立排序。
- **可能后果：**
  - 相同 Policy 和证据产生不同 PASS/UNKNOWN；
  - `false` 配置及 self-check 实例的意义不清；
  - 无法判断该字段是"允许非独立时间证据"还是仅"允许不形成排序结论"。
- **最小修正建议：**  
  三份文档必须统一选择：
  - 若 `false` 允许内部时间源支持结论：在 item 11 明确加入相同条件，并要求披露非独立性；
  - 若内部时间源永远不能支持排序结论：重写 POLICY 字段语义和相关示例，避免把 `false` 表现为可放宽该证据要求。

---

#### P1-05：链接读取失败的 `obs` 记录与必需的 `lt` 字段冲突，合法覆盖缺口无法表示

- **严重等级：** P1
- **位置：**
  - `docs/MANIFEST.md:99–103`，§3.1
  - `docs/MANIFEST.md:123–129`，§3.3
  - `docs/MANIFEST.md:387–404`，§10.2
- **准确原文：**
  - `lt` 对 `t=l` 为 required；
  - 缺失 required field → invalid manifest；
  - §10.2：`LINK_CHANGED ... never emitted; a link whose target was not read has no lt`；
  - 任一侧有 `obs` → `COVERAGE_GAP`。
- **反例：**
  ```json
  {"p":"a","t":"l","obs":"denied"}
  ```
  这是 §10.2 所设想的"链接目标未读取"状态：
  - 按 §10.2，应保留 entry，产生 COVERAGE_GAP，不产生 LINK_CHANGED；
  - 按 §3.1/§3.3，因缺少 `lt` 而是 invalid manifest，V gate 直接 NOT_PERFORMED。
  
  补 `lt:null` 违反 string 类型；补 `lt:""` 则是伪造目标证据。
- **可能后果：**
  - 相同读取失败被实现分别处理为 V UNKNOWN 或 MATCH+gap UNKNOWN；
  - comparison、记录集合和诊断语义无法互操作；
  - 实现可能为了通过 Schema 而编造链接目标。
- **最小修正建议：**
  - 允许 `t=l` 在带 `obs` 时省略 `lt`，并为其定义投影，例如 `{p,t,obs}`；
  - 或明确 `obs` 仅适用于 regular file，并另定义链接目标读取失败的合法表示；
  - 将 `p、t、s remain observations` 改为"p、t，以及 regular file 的 s"，避免对 d/l/o 暗示存在 `s`。

---

### 3.3 P2 问题

#### P2-01：MANIFEST worked example 仍不是完全一致的 conformant 示例

- **严重等级：** P2
- **位置：**
  - `docs/MANIFEST.md:541、551、561`
  - `docs/SPEC.md:275、722`
- **准确定位：**
  - 示例：`"integrity_arrangement": "protected_outside"`
  - 同一段输入说明：`no externally held expected reference`
  - 示例：`"limitations": []`
- **问题与反例：**  
  没有外部保存的预期引用，却声明 `protected_outside`，字段与输入直接矛盾。与此同时：
  - SPEC §6.4 要求披露威胁 8、9 未缓解；
  - SPEC §14.1 要求 E/F fixture 缺口在补齐前写入每份报告；
  - 示例 limitations 却为空。
- **可能后果：**  
  示例原因数组虽已修正，但整体仍会把未建立的保护安排和缺失限制声明传给实现者作为模板。
- **最小修正建议：**
  - 将 arrangement 改为实际值，或修改输入使其确有 declared-but-unestablished protected arrangement；
  - 填充强制 limitations；
  - 核对 `evaluated_party_write_paths` 是否也应包含 report storage。

#### P2-02：严格 Policy 示例使用当前域不可满足的 `invariant_set:"both"`，但没有警告

- **严重等级：** P2
- **位置：**
  - `docs/POLICY.md:163–190`，§7
  - `docs/MANIFEST.md:329`，§9.2
- **反例：**  
  "Strict third-party assurance"实例声明 `both`；workspace-fs v0.1.0 没有 explicit invariant syntax，因此该实例必然产生 T 类 `invariant_set_unsupported`，只能得到诊断性 UNKNOWN。
- **可能后果：**  
  读者可能把该实例当成可用于严格可信 PASS 的推荐配置。
- **最小修正建议：**  
  v0.1.0 示例改为 `domain_default`，或紧邻实例注明"schema-valid 但当前 domain 不可满足，仅产生诊断 UNKNOWN"。

#### P2-03：`hash_algorithms` 的字段定义与验证规则不一致

- **严重等级：** P2
- **位置：** `docs/POLICY.md:75、91、136`
- **准确原文：**
  - §2：只允许 `["sha256"]`，其他值无效；
  - §3：只要求"contains only values permitted"。
- **反例：**
  ```json
  "hash_algorithms": []
  ```
  空数组在"contains only"解释下可通过验证，但又不等于 §2 唯一允许的 `["sha256"]`。随后它对 sha256 Manifest 产生 V 类 `hash_algorithm`，而不是 T 类 `invalid_policy`。重复值 `["sha256","sha256"]` 也有类似歧义。
- **可能后果：**  
  相同配置得到不同原因类别和主原因。
- **最小修正建议：**  
  §3 明确要求数组长度恰好为 1，且唯一元素为 `sha256`。

#### P2-04：SPEC 的 conformance 定义未覆盖 nullable result reason、完整原因数组及第二记录数组

- **严重等级：** P2
- **位置：**
  - `docs/SPEC.md:604`
  - `docs/SPEC.zh-CN.md:604`
  - `docs/MANIFEST.md:589–595`
- **问题与反例：**  
  SPEC 只要求相同 classification、相同 result reason、相同 discrepancies。两个实现可以：
  - 主原因相同，但 `result_reasons` 的后续内容或顺序不同；
  - `coverage_gaps` 不同；
  - 对 DRIFT 空原因是否应使用 `null` 理解不同；
  
  却仍满足 SPEC 当前的 conformance 字面定义。
- **可能后果：**  
  MANIFEST 新增的确定性规则不能完全通过 SPEC conformance 检验。
- **最小修正建议：**  
  明确包括：
  - `result_reason`，包括 `null`；
  - 完整、有序的 `result_reasons`；
  - `comparison`；
  - `discrepancies` 和 `coverage_gaps`。  
  中英文同步修改。

#### P2-05：Manifest 的部分基础值域约束没有落入可执行校验

- **严重等级：** P2
- **位置：** `docs/MANIFEST.md:52–57、95–103、121–130`
- **反例：**
  ```json
  {"p":"a","t":"f","s":-1,"h":"sha256:<合法形式哈希>"}
  ```
  文件尺寸不能为负，但 §3.3 只明确检查 integer 类型。类似地，`p:""` 与"扫描根本身不是 entry、没有 path"的关系没有转化为明确的非空校验。
- **可能后果：**  
  外部供应的 Manifest 可能满足列出的结构检查，却包含不可能的文件系统观测，参与 root hash 和 MATCH 计算。
- **最小修正建议：**
  - 明确 `s` 必须为大于或等于 0 的整数；
  - 明确 `p` 必须为非空路径；
  - 将上述条件加入 §3.3 invalid manifest 列表和 conformance vectors。

---

### 3.4 P3 问题与建议

#### P3-01：`CONTENT_CHANGED` 同时承载尺寸证据和哈希证据，名称可进一步精确

- **严重等级：** P3
- **位置：** `docs/MANIFEST.md:379–408`
- **事实与推导：**
  - 尺寸差异足以确认 Manifest 投影中的独立字段差异；
  - 若两个尺寸值均为准确的字节数，不同尺寸也足以排除两个 regular-file 状态具有相同内容长度；
  - 但它不证明执行过内容读取或哈希比较。
- **反例：**  
  `s:1` 与 `s:2 + obs` 可确认尺寸状态不同，却不能报告"已比较哈希并发现不同"。
- **可能后果：**  
  当前条文已经清楚区分尺寸与哈希证据，因此不构成判定错误；仅机器 token 名称可能被下游误读。
- **最小修正建议：**  
  可不修改。若希望提高消费者可读性，增加 `evidence_basis:"size"|"hash"`，或在未来 Schema 中拆为 `SIZE_CHANGED` / `CONTENT_CHANGED`。不建议为本轮判定逻辑做强制重命名。

#### P3-02：仍有两处 open questions 交叉引用指向 §14

- **严重等级：** P3
- **位置：** `docs/MANIFEST.md:15、331`
- **问题：**  
  当前 Open Questions 是 §13，§14 是 Out of Scope。此前 §3.2、§3.3 和 §8.1 的相关引用已修复，但这两处遗漏。
- **可能后果：**  
  仅影响导航和维护。
- **最小修正建议：**  
  将这两处的 open questions 引用改为 §13。

#### P3-03：双记录和 DRIFT 空原因仍缺少明确的 conformance fixture

- **严重等级：** P3
- **位置：** `docs/MANIFEST.md` §10.2、§11.2、§12.3
- **问题：**  
  §10.2 已有尺寸差异+缺口的规范示例，§11.2 也允许 DRIFT 空原因，但 F01–F28 没有对应独立 fixture。
- **可能后果：**  
  后续实现可能回归为"缺口吞掉差异"或"为 DRIFT 人为编造原因"。
- **最小修正建议：**
  - 增加同路径双记录 vector；
  - 增加 DRIFT 空原因 vector，但只能在明确满足可信前置条件的 harness 下断言可信 DRIFT；
  - 当前默认 v0.1.0 harness 不得把 diagnostic UNKNOWN 冒充该 fixture 通过。

---

## 4. 第一轮问题逐项回归表

| 第一轮问题 | 状态 | 当前位置与理由 |
|---|---|---|
| 差异与覆盖缺口分离 | **CLOSED** | MANIFEST §10.2、§10.3、§11.1：两个维度、两个数组，只有 difference record 影响 outcome |
| 原因收集时序与步骤终止 | **CLOSED** | §10.3.3、§10.3.4：步骤 1 求适用性，步骤 6 只消费；步骤 4/5 显式终止 |
| `max_coverage_gaps` 阈值冲突 | **CLOSED** | MANIFEST §10.3、POLICY §2–§5、SPEC §6.4：固定为整数 0，不再作为容忍度 |
| 同一路径差异+缺口多记录 | **CLOSED** | §10.2：两个维度均发记录；`(p,kind)` 唯一并固定排序 |
| unsupported invariant set 分类 | **CLOSED** | §9.2、§10.3.2、POLICY §5：归为 T，诊断比较，不与 `invalid_policy` 重复 |
| time source 规则 | **PARTIALLY CLOSED** | 外部时间源为必填时的 freshness/quiescence token 已补齐；仍有 P1-03 的结构化时间源 token 缺口和 P1-04 的 false 语义冲突 |
| 重复路径 | **CLOSED** | §2.2、§3.3：完全重复 `p` 明确为结构错误，hash/join 前拒绝 |
| join 操作失败行为 | **CLOSED** | §10.3.1、步骤 3：操作失败不产生 verification report，也不伪装成 NOT_PERFORMED verdict |
| 空原因数组及 token 去重 | **PARTIALLY CLOSED** | §10.3.3 明确去重，§11.2 明确 PASS/DRIFT/UNKNOWN 表格；但 P1-03 的未映射失败仍可能破坏 UNKNOWN 非空 |
| Recovery point 与 relevance | **CLOSED** | §10.4 item 4、POLICY §2/§5：两种 relevance 来源统一使用同一 token |
| C/I declared 与 substantiated | **CLOSED** | POLICY §2、MANIFEST §10.4/§11.5：只比较 substantiated；但"等级如何满足最低值"是新的 P1-02 |
| 路径编码与 NTFS F25 | **CLOSED** | §12.4：仅说明 Win32/NTFS 无法物化输入，不再撤销 §2.1 的通用转义规则 |
| F28 未声明 C/I | **CLOSED** | F28 改为调用未声明 C/I，输出轴为 UNKNOWN，原因采用 required subset |
| `record_digest` 自引用及保护边界 | **CLOSED** | §6.6、§11、§11.3：覆盖完整 record、禁止自引用、明确不建立信任根，并定义报告字段 |
| 示例报告完整原因集合 | **PARTIALLY CLOSED** | 原因数组及主原因已重算；但 arrangement 与输入矛盾、limitations 为空，见 P2-01 |
| 交叉引用 | **PARTIALLY CLOSED** | root hash 和 §8.1 引用已修复；§0、§9.2 仍误指 §14，见 P3-02 |
| `diagnostic_only` 顶层语义 | **CLOSED** | §10.3.2、§11.1 已统一为报告级标记，记录不改写 |
| 新增边界 vectors 建议 | **PARTIALLY CLOSED** | F28/F25 等已修订；双记录及可信 DRIFT 空原因仍无独立 fixture，见 P3-03 |

没有将第一轮有效发现改判为 `INVALID FINDING` 的项目。

---

## 5. PASS/DRIFT/UNKNOWN 状态空间核查

### 5.1 四种差异/覆盖组合

以下假设基线已明确选择、join 成功，且 `V=T=∅`：

| 确认差异 | 覆盖缺口 | comparison | 判定分支 | 结果与原因 |
|---|---|---|---|---|
| 无 | 无 | `MATCH` | 步骤 6 | 无 P：PASS，`[]/null`；有 P：UNKNOWN，非空 |
| 有 | 无 | `DIFFERENCES` | 步骤 5 | DRIFT；无 P 时允许 `[]/null`，有 P 时取首项 |
| 无 | 有 | `MATCH` | 步骤 3 加 `coverage_gap`，步骤 5 | UNKNOWN，至少包含 `coverage_gap` |
| 有 | 有 | `DIFFERENCES` | 步骤 5 | DRIFT 并披露缺口；至少包含 `coverage_gap` |

这部分现在能够由六步流程推出，且 `MATCH + coverage_gaps` 已合法化。

### 5.2 V/T 覆盖关系

- **有 V：**
  ```text
  performed = false
  outcome = NOT_PERFORMED
  discrepancies = []
  coverage_gaps = []
  result = UNKNOWN
  diagnostic_only = false
  ```
  原因数组以首个 V token 开头。

- **无 V、有 T、join 成功：**
  ```text
  result = UNKNOWN
  diagnostic_only = true
  ```
  comparison 和记录保留，所有独立适用的 P token 保留，不得总结为可信 DRIFT。

- **join 操作失败：**  
  不产生 verification report，因此不属于上述三结果状态空间。

### 5.3 三种结果的原因数组规则

| 结果 | 规范推导 | 审查结论 |
|---|---|---|
| PASS | 只能由步骤 6 产生；V/T 已提前拦截，任何 P 都使其 UNKNOWN | **在已映射条件下成立** |
| DRIFT | 只能由步骤 5 产生；不要求 DRIFT 自身有 token | **成立，空数组及 null 合法** |
| UNKNOWN | V、T、P、coverage gap 均应提供 token | **存在 P1-03 反例，尚不能作为全称规则成立** |

### 5.4 DRIFT 空原因报告的逻辑合法性

合法状态必须同时满足：

```text
comparison.performed = true
comparison.outcome = DIFFERENCES
discrepancies 非空
coverage_gaps = []
diagnostic_only = false
V/T/P 均无适用 token
result = DRIFT
result_reasons = []
result_reason = null
```

差异记录本身就是 verdict 的证据，不需要额外发明 `drift` reason。当前默认 v0.1.0 harness 无法建立可信基线，因此不能把 diagnostic UNKNOWN 当作这种可信 DRIFT 示例。

---

## 6. V/T/P 原因规则核查

### 6.1 分类

- **V：** 阻止 join；NOT_PERFORMED。
- **T：** 允许诊断 join，但阻止可信 PASS 和 DRIFT。
- **P：** 不阻止已有可信差异证据，只阻止 PASS。

当前主要分类合理：

- `invalid_policy` 为 T；
- `integrity_reference`、`unsigned_baseline`、required baseline dimensions 为 T；
- `invariant_set`、`invariant_set_unsupported` 为 T；
- C/I、quiescence、metadata shortcut、policy provenance 为 P；
- coverage gap 为 P，但无差异时由四组合表独立得到 UNKNOWN。

### 6.2 收集与去重

已明确：

- 原因适用性在步骤 1 求值；
- `coverage_gap` 是 join 后的明确例外，在步骤 3 立即加入；
- 之后不再新增原因；
- T 不过滤 P；
- token 去重；
- 同类及跨类顺序固定；
- `result_reason` 在非空时等于首项。

### 6.3 尚未闭合之处

P1-03 表明，"每个 §10.4 失败都有 named reason"目前不是事实。因而：

- 原因排序算法本身确定；
- 但原因集合的**完整性**仍不能对所有输入保证；
- UNKNOWN 非空规则仍有反例。

---

## 7. Manifest 与 Policy 一致性核查

| 项目 | 结论 | 说明 |
|---|---|---|
| 必填字段与额外字段 | **不一致** | POLICY 禁止缺失/未知字段；SPEC 第 359 行却允许 unset 字段默认化 |
| 默认 Policy | 一致 | 只有未声明整个 Policy 时才使用 `apriv-default/0.1` |
| `max_coverage_gaps` | 一致 | 固定整数 0，其他值 invalid；不参与 verdict |
| 旧草稿兼容性 | 一致且已披露 | 明确属于 breaking change，不静默 clamp；在 Draft、无 released instance 的声明前提下保留 ID 可接受 |
| `allow_unsigned_baseline` | 一致 | 不等同于要求数字签名；核心仍是 protected expected root hash |
| `require_quiescent` | 基本一致 | 都要求 substantiated；但时间源为 false 时的规则受 P1-04 影响 |
| `require_recovery_point` | 一致 | 与 required relevance 使用同一 T token |
| `invariant_set` | 算法一致 | T 类语义一致；POLICY strict 示例缺少不可满足警告 |
| freshness | 基本一致但有冲突 | token 一致为 `baseline_dimension:freshness`；外部时间源为 false 时见 P1-04 |
| `time_source_outside_boundary_required` | **不一致** | MANIFEST item 11 可作无条件外部要求解释 |
| C/I declared/substantiated | 一致 | 只比较 substantiated |
| C/I 最低等级比较 | **不可唯一执行** | SPEC 非全序与 `meets` 未定义，见 P1-02 |
| `hash_algorithms` | **内部不一致** | 精确单元素数组与"contains only"不一致 |
| `allow_metadata_shortcut` | 一致但属于显式放宽 | 默认 false；允许时要求声明假设并测 false-negative，不能悄悄使用 |
| self-authored disclosure | **映射不完整** | allow=true 但缺 limitation 时无 token，见 P1-03 |

关于 Schema 标识：如果"无 released instance"不成立、外部已经分发旧草稿实例，则应提升 Schema 标识；资料包内无法独立证明外部分发情况，但当前兼容性说明已明确披露破坏性变化，没有隐藏兼容承诺。

---

## 8. 信任边界与证据模型核查

### 8.1 已确认正确的部分

- Agent 或 rollback mechanism 可写基线/证据时，声明不等于保护。
- 当前 DACL 或权限状态只反映当前，不证明持续保护。
- v0.1.0 不得把 integrity 标为 established。
- 签名只证明密钥持有者签署声明，不证明采集时内容正确。
- `manifest_digest`、`record_digest` 本身不建立信任根。
- `record_digest` 覆盖逻辑 record 的规范化内容，不包含自身，不哈希磁盘布局。
- declared、observed、substantiated 已分开。
- C 与 I 分轴，不合并为单一等级。
- I1 不被描述为抵御共享主机上的管理员或内核级对手。
- I2 要求无写路径及相应隔离/锚定条件。
- QUIESCENT 不能仅由空闲状态、进程检查或单对象稳定性证明。
- 默认 Policy 下，当前 v0.1.0 大量 fixture 只能 diagnostic，规范没有把未来信任能力写成现有能力。

SPEC §7.2 给出通用信任维度条件，MANIFEST §11.3 对 workspace-fs 增加 metadata/record integrity 要求。结合 SPEC 允许域特定接受标准的表述，这可解释为域规范增强，而不是必然冲突；实际实现应以更严格的域规则为准。

### 8.2 尺寸与 `obs` 的证据边界

当前 regular-file 规则基本清楚：

- `obs` 不撤销目录枚举得到的 `p`、`t`、`s`；
- 尺寸差异可确认投影字段不同，因此可形成有效差异证据；
- 尺寸差异不表示已经读取内容或比较哈希；
- 哈希类 `CONTENT_CHANGED` 必须两侧都有 `h`；
- 同尺寸且一侧 `obs` 不得仅凭 obs 产生内容差异；
- 尺寸差异与覆盖缺口可同时存在。

因此，修订记录中"尺寸只证明尺寸、是否足以支持 CONTENT_CHANGED"的开放事项，**不构成本轮 P0/P1 判定漏洞**；剩余主要是 P3 命名精确度问题。符号链接的 `obs/lt` 则是独立的 P1 数据模型问题。

### 8.3 仍需修复的信任问题

- C/I 最低等级没有可执行满足关系，见 P1-02。
- self-authored disclosure 和时间源结构失败可能无 token，见 P1-03。
- 外部时间源为 false 时是否允许内部时间证据不唯一，见 P1-04。
- worked example 的保护安排和 limitations 不一致，见 P2-01。

---

## 9. 中英文一致性核查

两份 SPEC 均为 795 行，已完整对照阅读。本轮修改的三处位置在中英文中对应一致：

| 内容 | 英文位置 | 中文位置 | 结论 |
|---|---:|---:|---|
| 覆盖缺口不得被 Policy 豁免 | §6.4，第 273 行 | 同位置 | 一致 |
| Policy 决定信任维度，不决定缺口容忍度 | §6.10，第 345 行 | 同位置 | 一致 |
| 结果原因仅在适用时记录，否则记录无适用原因 | §9 步 7，第 501 行 | 同位置 | 一致 |

其他关键语义：

- PASS/DRIFT/UNKNOWN 定义一致；
- 必要基线信任未建立时不得可信 DRIFT，一致；
- 缺失基线与操作失败不输出 verdict，一致；
- C/I 分轴和主机失陷边界一致；
- 时间源结构化要求一致；
- 覆盖缺口与有效差异并存规则一致；
- 未发现本轮英文 MUST 已加强而中文仍保留较弱措辞的情况。

但两版共同保留以下语义问题：

- 第 359 行的逐字段默认规则；
- C/I 非全序与最低阈值问题；
- conformance 对 null 和完整原因数组覆盖不足。

因此结论是：**中英文同步良好，但同步一致不等于规范语义正确。英文仍是规范裁决文本。**

---

## 10. fixture 与示例核查

### 10.1 F28 完整原因推导

在默认 Policy、当前 v0.1.0 harness、未声明 C/I 的前提下：

```text
V = ∅

T = [
  integrity_reference,
  unsigned_baseline,
  baseline_dimension:capture_context,
  baseline_dimension:completeness,
  baseline_dimension:integrity,
  baseline_dimension:provenance
]

P = [
  control_level,
  isolation_level,
  quiescence
]
```

合法结果：

```text
comparison = { performed: true, outcome: MATCH }
discrepancies = []
coverage_gaps = []
result = UNKNOWN
diagnostic_only = true
result_reason = integrity_reference
```

完整排序数组：

```text
[
  integrity_reference,
  unsigned_baseline,
  baseline_dimension:capture_context,
  baseline_dimension:completeness,
  baseline_dimension:integrity,
  baseline_dimension:provenance,
  control_level,
  isolation_level,
  quiescence
]
```

F28 只要求 `{control_level, isolation_level}` 为 subset 是合理的：

- 不会因更高优先级 T token 而产生错误 primary 断言；
- 若实现因 T 提前返回而过滤 P，会缺少这两个 token，从而测试失败；
- 两个轴均记录为 `substantiated:UNKNOWN`，与输入一致。

### 10.2 其他 fixture

- F07/F26 的 `ambiguous` primary 合法：属于 V，且 fixture 不应引入更早的 V。
- F13/F24 的 `scope_mismatch` primary 合法。
- F14 篡改的是存储 baseline，而不是重新采集结果；`invalid_manifest` primary 合法。
- F09 等 diagnostic fixture 使用 required subset，不会被默认 T 原因干扰。
- F15/F23 是同尺寸哈希差异，两侧哈希证据要求一致。
- N/A、SKIP、capture、diagnostic 均未被规范允许统计为原始 fixture 通过。
- 当前默认 harness 下，可信 PASS/DRIFT fixture 仍只能作为未来目标，不能冒充 v0.1.0 已通过。

### 10.3 示例问题

- F28 及原因数组推导正确。
- MANIFEST worked example 仍有 P2-01 的 arrangement/limitations 矛盾。
- POLICY strict 实例仍有 P2-02 的不可满足配置问题。
- DRIFT 空原因规则本身合法，但缺少可执行的可信 fixture；不能用当前 diagnostic run 替代。

---

## 11. 建议的最小整改清单

### 必须在阶段 1 验收前完成

1. **统一 Policy 缺失字段规则**  
   修改 SPEC 中英文第 359 行，明确缺失字段一律 `invalid_policy`，只有整个 Policy 未声明才使用默认实例。

2. **定义 C/I 最低等级满足关系**  
   给出逐轴包含关系或显式矩阵，修复 C3/C2、I2/I1 的判定歧义。

3. **补齐所有 PASS 失败的 token 映射**  
   至少覆盖：
   - self-authored limitation 缺失；
   - fields_relied_on 缺失；
   - time source 结构无效。  
   确保 UNKNOWN 永远非空，步骤 6 不会在失败条件下因"无 P"而 PASS。

4. **统一时间源字段为 false 时的语义**  
   同步 MANIFEST、POLICY、SPEC 中英文，明确内部时间源何时能支持 freshness/quiescence。

5. **修复链接 `obs/lt` 数据模型**  
   给出不伪造链接目标的合法 coverage entry 表示。

### 同轮应完成的非核心修订

6. 修正 MANIFEST worked example 的 integrity arrangement 和 limitations。
7. 为 POLICY strict 实例改用 `domain_default`，或注明其只能诊断 UNKNOWN。
8. 将 `hash_algorithms` 校验固定为恰好 `["sha256"]`。
9. 扩展 SPEC conformance，覆盖 null、完整原因数组、comparison 和 coverage_gaps。
10. 增加 `s >= 0`、`p != ""` 的 Manifest 校验。
11. 修正 §0、§9.2 的 open questions 引用。
12. 后续补充双记录和可信 DRIFT 空原因 vectors；不得使用不满足信任前提的 harness 冒充通过。

---

## 12. 是否建议阶段 1 通过

**不建议阶段 1 通过，结论为 FAIL。**

理由：

- P1-01 至 P1-04 直接影响核心 PASS/UNKNOWN 或最低信任门槛；
- P1-05 使规范定义的链接异常状态无法可靠互操作；
- 第一轮回归虽然大部分关闭，但不能抵消这些新发现的跨文档问题。

建议：

1. 只进行上述最小规范整改，不需要扩大阶段范围或启动阶段 2。
2. 整改后再次独立审查，重点复算：
   - 所有 §10.4 失败是否都有 token；
   - UNKNOWN 非空是否为可证明的全称性质；
   - C3/min C2、I2/min I1；
   - 外部时间源字段为 true/false 的两组状态空间；
   - 链接 `obs` 的合法 Manifest、comparison 和记录数组。
3. 在这些问题关闭前，不建议进入阶段 2。

本次仅进行只读审查，未修改任何文件，未提交 Git，也未启动阶段 2。

---

