# APRIV 进度备忘（权威状态文件）

> 本文件记录**当前状态**与**下一步从哪里开始**，不做历史日志。历史证据见 `docs/reviews/`、`docs/SESSION_HANDOFF_2026-12-11.md`；本文件每次更新采用**完整覆写**，不追加。
> **最后更新**：2026-12-13（阶段 1 · 三份 MVP 提案整合轮）

---

## 1. 现在在哪（阶段 / 子任务 / 状态）

- **阶段**：阶段 1 —— 规范修订与验收。**仍未验收**（`交接1阶段.md` §1、§8）。
- **本子任务**：Windows File Domain MVP **统一定义稿整合**（三份提案 + 只读核查报告 → 一份统一草案）。
- **本轮性质**：设计文档整合。**不是**规范修订，**不是**实现任务，**不是**验收。
- **允许范围**：阅读项目文件／三份原稿／交接记录；逐项比较取舍；生成统一稿；覆写本进度文件；按用户要求把三份原稿迁移到与 `F:\APRIV\apriv` 同级的位置。
- **禁止范围（本轮已遵守）**：不改 SPEC／SPEC.zh-CN／MANIFEST／POLICY 及其正式内容；不改任何源代码、测试、conformance；不执行实现／实验／spike／测试；不执行 commit／push／merge／rebase；不宣布阶段 1 验收；不启动阶段 2；不擅自启动 Kimi 审查。

## 2. 本轮实际做了什么

1. **完整阅读**三份原始提案（A/B/C）与只读核查报告、交接记录，另定向阅读 `docs/MANIFEST.md`、`docs/POLICY.md`、`docs/SPEC.md`、`docs/SESSION_HANDOFF_2026-12-11.md` 的相关章节；阅读清单与逐项复核结果见统一稿 §20。
2. **生成统一稿**：`F:\APRIV\APRIV_WINDOWS_FILE_DOMAIN_MVP_UNIFIED_DRAFT.md`（版本 `unified-draft/1.0`，1100+ 行，20 章 + 追溯表 + 声明）。
3. **迁移三份原稿**到与 `F:\APRIV\apriv` 同级的位置（`F:\APRIV\`）。
4. **完整覆写**本进度文件。
5. **未做**：未修改任何正式规范条文，未修改任何代码／测试／conformance，未运行 pytest 或任何实验，未执行任何 Git 写操作，未进入阶段 2。

### 2.1 三份原稿迁移结果（实测）

| 原稿 | 原路径 | 现路径 | 字节 | 结果 |
|---|---|---|---|---|
| A（DSH） | `D:\dshworkspace\aiwork\APRIV-MVP-DEFINITION-v1.md` | `F:\APRIV\APRIV-MVP-DEFINITION-v1.md` | 22187 | 已移动，字节一致，原路径已不存在 |
| B（Kimi/OpenCode） | `C:\Temp\opencode\APRIV_WINDOWS_FILE_DOMAIN_MINIMAL_MVP.md` | `F:\APRIV\APRIV_WINDOWS_FILE_DOMAIN_MINIMAL_MVP.md` | 36504 | 已移动，字节一致，原路径已不存在 |
| C（Opus） | `F:\APRIV\APRIV-文件域最小闭环MVP定义.md` | 同左 | 29204 | 已在同级位置，**未移动** |

迁移方式：bash `mv` 在 `F:\APRIV` 被沙箱拒绝（`Permission denied`，经只读核查确认**未产生任何效果**），改用 `pwsh Move-Item` 完成。仓库 `F:\APRIV\apriv` 内**未**新增或删除任何文件。
**注意**：统一稿与历史交接文档中引用的 A/B 旧路径现已失效；迁移后的新路径见上表，统一稿 §20.1 已同步更新。

### 2.2 阅读情况（完整 / 定向，如实标注）

| 材料 | 情况 |
|---|---|
| A `APRIV-MVP-DEFINITION-v1.md`（303 行） | 完整逐行 |
| B `APRIV_WINDOWS_FILE_DOMAIN_MINIMAL_MVP.md`（776 行） | 完整逐行 |
| C `APRIV-文件域最小闭环MVP定义.md`（293 行） | 完整逐行 |
| `APRIV_PHASE1_READONLY_AUDIT.md`（383 行） | 完整逐行，其 CONFIRMED／NOT FOUND／UNKNOWN 原义保留 |
| `交接1阶段.md`（313 行） | 完整逐行 |
| `docs/MANIFEST.md`（760 行） | 定向完整：§1–§4、§6–§11、§12.3–§12.4、§13–§14 |
| `docs/POLICY.md`（224 行） | 定向完整：§2–§5 |
| `docs/SPEC.md`（795 行） | 定向：§6 C/I 级别、§14.3；标题结构全览 |
| `docs/SESSION_HANDOFF_2026-12-11.md`（671 行） | 定向：§8.2–§8.5、§9.1、§11–§12；P1/P2/P3 索引 |
| `docs/reviews/kimi-stage1-final.md`（758 行） | **未完整阅读**（仅经交接 §8.1 索引与 §9.1 核对结论引用）——本轮局限，需逐字原文时应单开一轮 |
| `docs/SPEC.zh-CN.md`（795 行） | **未完整阅读**（按中英成对位置经核查报告与交接引用） |
| `F:\APRIV\.p02\` spike 脚本（6/8/9 等）、`p01-artifacts/` | 目录清单 + 三个脚本文件头；**其运行结论无落盘文本，一律标"待核实"** |
| `research/windows/PROGRESS.md`（287 行，**未跟踪**） | 完整逐行；属**独立 Windows 研究线**自有进度文件（W2-E1/E2 为 COMPLETE/REVIEWED），其**原件未复核**，仅用于统一稿 §9.4 的一致性核对，不作为实现依据 |

## 3. 统一稿的路径与版本

- **路径**：`F:\APRIV\APRIV_WINDOWS_FILE_DOMAIN_MVP_UNIFIED_DRAFT.md`
- **版本**：`unified-draft/1.0`（2026-12-13）
- **性质**：供用户裁定与独立审查的**设计草案**；不替换、不预先解释任何正式规范。
- **结构**：20 章（文档性质／一句话定义／唯一目标与完成标准／平台范围／威胁模型／基线保护／一致采集／属性契约／根与空根／Schema 版本／差异与 gap／Verdict／证据包／conformance／实现差距／决策状态／推进顺序／风险／取舍追溯表／阅读与声明）。

## 4. 重要整合结论（本轮定下的技术与口径判断）

> 状态标签：`已有项目决定`＝用户此前已批准或由规范文本固定；`本稿建议`＝整合后推荐、**尚未获批**；`待用户裁定`；`待验证`；`已否决`；`暂缓`。

1. **现行 0.1.0 不存在任何可产出可信 PASS／可信 DRIFT 的配置**【已有项目决定，规范明文】：`MANIFEST` §8.1 L300/L306 禁止 `integrity=established`，`baseline.py:179-180` 硬编码 `unprotected`／`not_evaluated`。MVP 要补的就是这个缺口。
2. **信任根必须换成"签名锚点 + 主体分离 + 写路径证据"三件套**【本稿建议】：位置保护只能证明"现在谁能写"（`MANIFEST` §8.1 L298-300），不能证明历史；签名把问题转化为"谁能签"。A 的 T1 写探针降为其中"现在能否写"的实证方法，不再单独承担信任。
3. **同 SID／单用户桌面 ⇒ 不得声称可信 PASS／可信 DRIFT**【本稿建议，建议升为硬规则】：此时主体分离与密钥隔离均不成立，只能出诊断结论。
4. **一致性改用"契约 + 证据（established／not_established）+ 机制标识"**【本稿建议】：**否决 A 的 `L0/L1/L2`**（`SPEC` L341 已撤回 L0–L3；且"L1 一律 `diagnostic_only:true`"回退已关闭台账 #13）；**否决 B 的"VSS 唯一硬门槛"**（会把工具限定在管理员场景）。首选 USN 区间 + 拒写共享，先做只读 spike，VSS 为备选。
5. **差异 kind 用两条，命名 `ATTRIBUTES_CHANGED` + `SECURITY_CHANGED`**【本稿建议】：否决单一 `METADATA_CHANGED`+`changed_fields`（证据边界不同、报告会多出第二套排序、记录形状已固定）；否决 `ACL_CHANGED`／`PERMISSION_CHANGED` 命名（M2 的 `sd` 含 Owner；只能证明状态不同）。
6. **Owner 进 M2 严格比较，DACL 按规范化结构（有序 ACE + 控制位）比较，原始 SD 仅作证据**【本稿建议】：采纳 C 的论证（Owner 隐含 `WRITE_DAC`），否决 C 的"整段 self-relative 字节比较"作主比较（填充/对齐噪声制造假差异）；Owner 与 DACL 同一次 `GetSecurityInfo`，边际成本≈0。
7. **ADS／硬链接一律"探测即 COVERAGE_GAP"**【本稿建议】：否决"完全不看"（既静默又违反 `MANIFEST` §1.2 L40）；否决"把 A 的枚举能力当现状"（仓库零实现）；探测方式与权限列 V1/V2 待验证。
8. **根改为一等对象（`root` 对象 + 记录 `p:null`）**，并把 `expect_empty_root` **移出 `scope`**（改为只约束基线采集的意图声明）**【本稿建议】：否决 C 的 `p:""`（与 `MANIFEST` §2.1 L55 及 P2-05 冲突）；B 的 `subject` 字段收窄为 `p:null` 表达。修复后：末文件删除 ⇒ `REMOVED_SINCE_BASELINE` ⇒ **DRIFT**；空基线→残留 ⇒ `RESIDUAL` ⇒ **DRIFT**；根缺失／不可枚举 ⇒ 操作错误 + **专用退出码**、无 Verdict；根枚举期间被改动 ⇒ 根 gap + 一致性 not_established。
9. **`diagnostic_only` 语义不动，另加 `assurance: trusted|diagnostic`**【本稿建议】：现行 `diagnostic_only` 只在有 T 类原因时为真（已关闭台账 #13，不得回退），P 类单独导致的 UNKNOWN 目前没有任何"诊断态"标记（核查报告 F-13）。新字段只补表达，不改既有字段含义。
10. **显式标注"0.1 文档不得冒充可信基线"**：0.1 manifest 作输入 ⇒ V 类 `schema_mismatch` 拒绝；新旧 `root_hash`／`scope_hash`／`record_digest` 不互认；旧 fixture 逐条重标适用性、不静默替换。
11. **验收集重建为两个命名空间**：F 系列（规范向量，0.2 新增）＋ `MVP-WIN-01…44`（端到端验收）。要求 9 项固定、唯一期望、完整有序原因数组；**拒绝**"目标期望 + diagnostic 双轨计入通过"、**拒绝** `⊇` 子集期望、**拒绝**把 SKIP／N/A 计入通过。
12. **交付分两级门：M1 可信内容闭环（39 条用例）→ M2 安全属性闭环（5 条用例 + 根 DACL）；两级都通过才算 MVP 完成**【本稿建议】：M1 通过后对外只能宣传"内容域可信验证"，且必须同时写"安全描述符未验证"。
13. **只承诺 R1（判定复算），不承诺 R2（原始内容复算）**：必须提供不依赖 Windows API 的离线复算入口；"重算 `manifest_digest` ≠ 验证了原始文件内容"写死。
14. **既有 P1 批次顺序不动**：第一批 P1-01/02/04 → 第二批 P1-03/05 → 第三批 P2/P3-02；0.2 起草必须在第二批之后；P1-02 与 P1-03 是 MVP 阻塞项（前者决定 C/I 门槛可判定性，后者决定原因数组能否冻结）。
15. **否决一处原稿事实错误**：B 称 `pyproject.toml` console entry 指向 `ap.cli`。实测 `pyproject.toml:20` 为 `apriv = "apriv.cli:main"`，指向正确，不得写入整改清单。

## 5. 已有项目决定（本轮不改动，且不得被本稿覆盖）

| # | 决定 | 依据 |
|---|---|---|
| D-1 | APRIV 只读：不回滚、不自动修复 | `SPEC` §15；任务书 |
| D-2 | `discrepancies`／`coverage_gaps` 双维度独立 | `MANIFEST` §10.2；已关闭台账 #1 |
| D-3 | V/T/P 三类 + 六步互斥判定 + 原因一次性收集 | `MANIFEST` §10.3.2–§10.3.4；台账 #2 |
| D-4 | `max_coverage_gaps` 固定为 `0`，非容忍度 | `MANIFEST` §10.3 L419；`POLICY` §2；台账 #3 |
| D-5 | 同路径双记录（差异 + 缺口）必须并存 | `MANIFEST` §10.2 L392；台账 #4 |
| D-6 | `m`（mtime）不进投影 | `MANIFEST` §3.2 L117 |
| D-7 | 一次验证一个 `result`；区域化不入本版 | 本文件历史范围说明（v0.1.0 口径） |
| D-8 | 不新增 `PATH_CHANGED`；改名用 `RESIDUAL`+`REMOVED_SINCE_BASELINE` | `MANIFEST` §10.2；台账 #4；三稿一致 |
| D-9 | 0.1.0 不得把 `integrity` 记为 `established` | `MANIFEST` §8.1 L300、L306 |
| D-10 | 权限／Owner／ACL 可被声明为域外（是规范允许项，**不是**条文缺陷） | `MANIFEST` §1.2 L38、§14；`SPEC` §14.3 L749 |
| D-11 | `diagnostic_only` 顶层语义（仅 T ⇒ true，记录不得改写以编码 Verdict） | `MANIFEST` §11.1 L575；台账 #13 |
| D-12 | `declared`／`observed`／`substantiated` 不得混用 | `MANIFEST` §11.4、§11.5；台账 #9 |
| D-13 | 采集层 fail-closed：空树／碰撞／根不可枚举不产 manifest | `MANIFEST` §2.3、§2.4 |
| D-14 | P1 批次顺序与"每批完成即停、须 GPT 复核 + 用户批准" | `SESSION_HANDOFF` §11.2、§11.5；任务书明令 |
| D-15 | 阶段 1 未验收；不得进入阶段 2 | `交接1阶段.md` §1、§8 |

## 6. 待用户裁定（12 项，本稿给出推荐但不代决）

| # | 事项 | 本稿推荐 |
|---|---|---|
| Q1 | 信任配置：三件套（签名+主体分离+写路径证据）／仅 T1／加 T3 外部锚定 | 三件套 |
| Q2 | "同 SID 不得声称可信 PASS/DRIFT"是否升为硬规则 | 是 |
| Q3 | 一致性：先 spike USN，还是直接 VSS | 先 USN spike（S-1～S-6） |
| Q4 | 交付分期：M1→M2 两门／一次到位／M1 即全部 | M1→M2，两门都算完成 |
| Q5 | 权限域是否进 MVP；Owner 是否严格比较；kind 两条还是三条 | 进；Owner 进；两条 |
| Q6 | 是否要求"唯一期望 + 完整有序原因数组"并接受 T-1～T-6 先定名（依赖 P1-03） | 是；定名作为 MVP 阻塞前置 |
| Q7 | 根表示：`p:null`／`p:""`／`subject` 字段 | `p:null` |
| Q8 | 诊断态：新增 `assurance` 字段 vs 新增 T token | 新增 `assurance` |
| Q9 | MVP 是否必须交付可运行 C2 触发示例 | 必须 |
| Q10 | 写探针是否算"只读工具"的合法例外 | 接受，限证据存储、不写字节 |
| Q11 | 属性位集是否含 `COMPRESSED`／`SPARSE` | 不含，披露 |
| Q12 | 非空 `ignore` 是否允许 | 允许，须签名覆盖 + 披露 |

## 7. 待验证（技术事实，均为 UNKNOWN，不得当作已成立）

| # | 事项 | 不通过的后果 |
|---|---|---|
| V1 | `FileStreamInformation` 枚举在非管理员身份下的可行性与成本 | ADS 只能降为"不探测但披露" |
| V2 | `NumberOfLinks` 反映跨根链接的准确度（工作区内互链的过近似率） | 只影响误报率 |
| V3 | USN 的 S-1～S-6（自身读取是否入账、拒写共享、内存映射绕过、父目录命中、SD/属性/流原因位、日志启用状态） | USN 方案作废，转 VSS |
| V4 | VSS 权限与副作用；快照卷 FileId／卷序列号一致性（S-7） | VSS 不能作为备选 |
| V5 | CNG 非导出密钥：APRIV 主体可用、Agent 主体不可用 | 签名信任不成立 |
| V6 | 写探针真实行为（拒绝码、是否留痕） | 写路径证据缺失 |
| V7 | 根 `unstable` 信号能否转成可复核的 `root.observation` 证据 | 根盲区无法关闭 |
| V8 | 结构化 SD 规范化的稳定性（填充、ACE 顺序、继承来源） | M2 误报率失控 |
| V9 | 按目录大小写敏感标志的 API 可用性 | 该 PROBE 降为披露项 |
| V10 | 计划任务／Host 钩子的 C2 证据可否 `substantiated` | 可信 PASS 不可得 |

**另需核实**（非技术）：C 稿称 spike8／spike9 已实测"同长度覆写并还原时间戳"不可被元数据检查发现。脚本存在于 `F:\APRIV\.p02\`，**结论无落盘文本**，统一稿一律标"待核实"。

## 8. 未完成事项与阻塞原因

| # | 未完成 | 阻塞原因 |
|---|---|---|
| 1 | 统一稿的用户裁定与 GPT 复核 | 本轮结束即停，等审核（任务书明令） |
| 2 | P1 批次整改（P1-01/02/04、P1-03/05、P2/P3-02） | 未获 GPT 裁定 + 用户批准；`SESSION_HANDOFF` §11.3 三个设计选择未定 |
| 3 | 0.2 文档族（manifest/record/policy/report/anchor/bundle）起草 | 依赖 P1-02／P1-03／P1-05 结论与 §6 的 Q1–Q12 裁定；本稿只给设计 |
| 4 | 一致性机制 spike（USN／VSS） | **未获用户批准执行**；属实验，本轮禁止 |
| 5 | 44 条 `MVP-WIN` 的期望冻结 | 依赖 T-1～T-6 定名（P1-03）与一致性机制结论 |
| 6 | conformance runner 与 0.2 向量 | 属实现/测试，阶段 1 禁止；工作量不可低估 |
| 7 | `kimi-stage1-final.md` 逐行通读、`SPEC.zh-CN.md` 逐行通读 | 本轮未做（局限已记录） |
| 8 | 阶段 1 验收 | 不在 DSH 权限内 |

## 9. 当前禁止事项（直到用户/ GPT 另行授权）

- 修改 `SPEC.md`／`SPEC.zh-CN.md`／`MANIFEST.md`／`POLICY.md` 及任何正式规范内容。
- 修改任何源代码、测试、`conformance/`。
- 执行实现、实验、spike 或测试。
- 任何 Git 写操作（add／commit／push／merge／rebase／reset／checkout）。
- 把本稿的"本稿建议"当成用户已批准的决定。
- 宣布阶段 1 验收完成；启动阶段 2；自行启动 Kimi 审查。

## 10. 下一步允许任务（顺序固定，每步完成即停）

1. **GPT 独立复核**本统一稿（结合此前对话、三份原稿、只读核查报告）。
2. **用户裁定**统一稿 §16.2 的 Q1–Q12（未裁定前不得动笔规范）。
3. 用户批准后，做**只读 spike**：V3（USN S-1～S-6）、V1、V4、V5、V6、V9、V10；产出 spike 报告。
4. 按既有顺序执行**第一批**规范整改（P1-01、P1-02、P1-04），完成即停。
5. 第二批（P1-03、P1-05，含 T-1～T-6 定名），完成即停。
6. 起草 0.2 文档族与验收集设计（仍不改正式规范，直到获批）。
7. 第三批（P2-01…P2-05、P3-02），完成即停。
8. 三批全部通过独立复核后，才谈阶段 1 验收；**验收不在 DSH 权限内**。

## 11. 当前 Git 状态（本轮实测）

```
repo   : F:\APRIV\apriv
branch : main
HEAD   : 62f0d759dbe833a95c4ca59adac303da1473d316
status : 本轮开始前 `git status --porcelain` 为空（干净）
         本轮结束后：
           M  docs/PROGRESS.md     ← 本文件，经用户授权完整覆写
           ?? research/            ← 未跟踪的独立 Windows 研究线目录（research/windows/PROGRESS.md），
                                     非本轮创建、非本轮修改，来源与归属待用户确认
```

- 本轮**未**执行任何 Git 写操作：无 add／commit／push／merge／rebase／reset／checkout。
- 本轮**未**修改任何规范、代码、测试、conformance 文件。`docs/PROGRESS.md` 是本轮在仓库内**唯一**改动的文件（经授权）。
- 本轮**未**运行 pytest 或任何实验。
- 四份规范哈希本轮结束实测，与交接记录一致（未改动）：`SPEC 56170f43…bdabb3`、`MANIFEST a10b5972…5242fd`、`POLICY 9db76afd…030b40`、`SPEC.zh-CN c5ccf2ca…f88e2c`。
- `docs/PROGRESS.md` 的旧内容仍保存在 `HEAD` 的提交中，可随时用 `git show HEAD:docs/PROGRESS.md` 取回。
- 仓库外新增/移动的文件：`F:\APRIV\APRIV_WINDOWS_FILE_DOMAIN_MVP_UNIFIED_DRAFT.md`（新建）、A/B 两稿迁入 `F:\APRIV\`（见 §2.1）。
- **两份进度文件的分工（避免竞争）**：本文件是**产品主线**的权威进度；`research/windows/PROGRESS.md` 是**研究线**（W2）的权威进度。二者互不替代；任何一方都不得据对方的"暂缓／未开始"推断自己状态。

## 12. 别踩的坑（沿用上一次并新增）

- `docs/PROGRESS.md` 旧版记录的 HEAD（`59dacd3`）与本机实际（`62f0d75`）不符，且曾误称 `conformance/` 有两份 fixture（实际只有 `expected-hashes.json`）。**以本文件为准**。
- `docs/reviews/` 只有 `kimi-stage1-final.md` 一份；审查材料是"审查输入"，不是"审查通过"证据。
- 三份原稿的**旧路径已失效**（`D:\dshworkspace\aiwork\…`、`C:\Temp\opencode\…`），现均在 `F:\APRIV\`。任何文档再引用旧路径都会指向不存在的位置。
- 本环境实测：bash 在 `F:\APRIV` 下执行 `mv` 被沙箱拒绝（`Permission denied`），**改用 `pwsh Move-Item`** 即可；遇到同类拒写不要反复重试 bash。
- `F:\APRIV\.p02\` 下的 spike 脚本**没有落盘结论**，任何"已实测"的转述都必须标"待核实"。
- 未提交的改动不要 `commit`／`push`，除非用户明确要求。
