# APRIV 进度备忘（权威状态文件 · 产品主线）

## 状态快照（生成时）

- 生成时间：`2026-12-15T03:46:37+08:00`（Asia/Shanghai，精确到秒）。
- 生成时 HEAD：`01d1cd3649a9fdbf762ac89608730a9034ef82fa`（分支 `main`）。
- 生成时 `git status --porcelain --untracked-files=all` 摘要（未提交工作树）：

```text
 M README.md
 M README.zh-CN.md
 M docs/MANIFEST.md
 M docs/PROGRESS.md
 M docs/reviews/F7_REPORT_SCHEMA_2026-12-15.md
 M src/apriv/cli.py
 M src/apriv/report_schema.py
 M src/apriv/verify.py
 M tests/test_cli.py
 M tests/test_report_schema.py
 M tests/test_verify.py
?? .github/workflows/ubuntu-ci.yml
```

本块是**生成时快照**，只描述生成时的树。提交后的状态以该快照作为历史记录，不用“以 git log -1 为准”之类的说法替代；下一轮再生成新的快照。

最后更新于 2026-12-15。 [开发原则与 MVP 范围](PRINCIPLES.md)

本页验证记录使用以下证据等级：**当前可复算**表示按仓库内文档的命令和材料即可重跑；**历史存档**表示原始记录或副本可取得，但当前仓库不能独立复算；**不可核验声明**表示只有文字或元数据，原始日志或产物当前不可取得。文中的“模型/Agent 审查（独立于实现者）”表示执行者与实现者分离的模型或 Agent 审查角色。

## 仓库与阶段

- F7 报告 schema 与字段校验修改已提交在 `01d1cd3`；本轮 Qwen 审查后的加固修改、生成时 HEAD 与工作树清单见顶部“状态快照（生成时）”。F7 首轮开工时 `HEAD` 为 `03b743cdfd312227011bdce6eb5bf662e3fc33e4`（短哈希 `03b743c`）；`6573523` 是此前 V Gate 修复与文档修复的历史状态，`03b743c` 已提交证据与平台测试收口。F7 首轮开始前的状态见 [上一轮记录](reviews/EVIDENCE_PLATFORM_FIX_2026-12-15.md)。
- 产品主线处于 **0.1.0 早期 MVP 实现阶段**。首个普通文件诊断闭环已有针对 `bda5565` 的限定范围模型/Agent 审查（独立于实现者），该结论属于历史存档。当前修复版的模型/Agent 复评、正式用户验收及阶段推进仍待定。 [首个闭环审查](reviews/FIRST_FIXTURE_REVIEW.md)

## 当前实现

| 环节 | 实现状态 |
|---|---|
| 采集 | `apriv capture` 从本地 NTFS 工作区采集并读回验证 `record.json` 和 `manifest.json`。普通文件在同一个已核验句柄上读取并计算 SHA-256。基线记录的 `trust_status` 为 `not_evaluated` |
| 比较 | `apriv verify` 显式加载基线。基线通过本地校验时复用其 scope 采集工作区，再检查两份候选。基线校验阻止采集时，单独预检该候选与适配器 profile 的兼容性。V 类条件通过后按相对路径配对 |
| 判定 | CLI 使用 `POLICY.md` §1 的完整内置 `apriv-default`（`0.1.0`），当前只输出 `UNKNOWN`。V 阻断时为 `NOT_PERFORMED`，完成比较时 `MATCH` 和 `DIFFERENCES` 均属诊断。完整性引用与必要可信维度持续触发 T 门，可信 `PASS` 和 `DRIFT` 仍待实现 |
| 报告 | stdout 的 JSON 保留基线记录、已解析的 Manifest 候选、默认 Policy、有序原因、可用原声明及独立校验的摘要。顶层 scope 优先使用有效观测 scope，不可用时回退到有效基线 scope。报告显式记录未知的独立性信息和存储写权限。完整校验通过的基线保留记录中的完整性保护安排，状态为 `declared_only`。基线摘要没有受保护外部引用。`apriv-report/0.1` 的机器可读结构契约见 `src/apriv/apriv-report-0.1.schema.json`（作为 `apriv` 包数据随安装包分发），校验入口为 `src/apriv/report_schema.py`，只通过 `importlib.resources` 读取 schema |
| 报告校验 | `verify_workspace` 在返回报告前调用 `validate_report()`；校验失败按操作错误失败关闭，不返回或输出不合规报告，CLI 退出 `1` 且 stdout 为空。新增 `apriv validate-report REPORT`：合法报告退出 `0` 并输出 `{"valid":true}`；schema 违规退出 `2` 并输出 `{"valid":false,"errors":[...]}`；文件不可读或不是合法 JSON 退出 `1`，错误写 stderr。schema 校验器对未知关键字按白名单 fail-closed，加载或校验前递归扫描 |

首个真实 fixture 在非空目录中把 `payload/state.bin` 从 `alpha\n` 改为同样为 6 字节的 `omega\n`。实测得到 `DIFFERENCES`、一条 `CONTENT_CHANGED`、`result = UNKNOWN` 和 `diagnostic_only = true`。未改写的对照得到 `MATCH + UNKNOWN`。模型/Agent 审查（独立于实现者）的结论限于该闭环和实测分支，证据等级为历史存档。 [首个 fixture 模型/Agent 审查](reviews/FIRST_FIXTURE_REVIEW.md)

可记录的普通文件读取失败会保留 `obs` 和枚举大小，在 join 后产生 `COVERAGE_GAP`。V Gate 报告的 `comparison.performed=false`，差异与覆盖缺口数组为空，`diagnostic_only=false`。`limitations` 标明阻断 join 的 V 原因，`result_reasons` 仍按 V → T → P 排序保留实际适用的条件。`scope.coverage_note` 说明 join 覆盖率未评估。已保存基线不可读取、采集未产出 Manifest 或 join 运行失败时，CLI 退出 `1`，stdout 为空，错误写入 stderr。生成 `UNKNOWN` 报告时退出 `2`。 [CLI 快速开始](../README.zh-CN.md#快速开始) · V gate 实施报告原文见项目外部档案 `stage1\reviews\V_GATE_UNKNOWN_REPORT_FIX.md`

## V Gate 实现与验收

Kimi 的模型/Agent 审查（独立于实现者）对首轮 V Gate 工作树给出 **PASS WITH LIMITATIONS**。该审查复验了 V 门核心行为与原因排序，并要求在主张完整符合 §10.1 和 §11 前先处理 F1、F3、F4。后续修复的实现和 Agent 自测见表，修复版模型/Agent 复评与正式用户验收待进行。该审查 §7–§8 原文见项目外部档案 `stage1\reviews\KIMI_V_GATE_UNKNOWN_INDEPENDENT_REVIEW.md`，证据等级为历史存档。

| 发现 | 工作树实现 | Agent 自测 | 模型/Agent 审查（独立于实现者） | 正式验收 |
|---|---|---|---|---|
| F1 复合 V 原因 | 已修复，独立收集可判定原因（当前可复算） | 碰撞、无效 scope、算法的复合向量回归通过（历史存档） | 首轮部分确认缺陷，修复版待复评（历史存档） | 待用户验收 |
| F2 原因排序 | 原有 §11.2 顺序保留（当前可复算） | 定向回归断言完整顺序（历史存档） | 首轮确认符合 §11.2，后续变更在上述复评范围内（历史存档） | 待用户验收 |
| F3 scope 回退 | 已修复，观测 scope 不可用时保留有效基线 scope（当前可复算） | schema/domain 不受支持的字段回归通过（历史存档） | 首轮确认缺陷，修复版待复评（历史存档） | 待用户验收 |
| F4 报告引用语义 | 已修复，区分摘要可用性、原声明和校验状态（当前可复算） | 损坏记录、scope、根哈希及未采集等分支回归通过（历史存档） | 首轮部分确认缺陷，修复版待复评（历史存档） | 待用户验收 |
| F5 独立性字段 | 已修复，补齐声明并记录未知项（当前可复算） | 诊断比较、V 报告和直接调用回归通过（历史存档） | 首轮部分确认缺陷，修复版待复评（历史存档） | 待用户验收 |
| F6 完整性安排来源 | 已修复，保留通过本地校验的记录声明（当前可复算） | 两种保护声明、V 门及无效记录分支回归通过（历史存档） | 首轮确认缺陷，修复版待复评（历史存档） | 待用户验收 |

各轮 V Gate 修复与自测原文存于项目外部档案 `stage1\reviews\`，按首轮、F1 / F3 / F4、F5 / F6 顺序为 `V_GATE_UNKNOWN_REPORT_FIX.md`、`V_GATE_UNKNOWN_F1_F3_F4_FIX.md`、`V_GATE_UNKNOWN_F5_F6_FIX.md`。

| 2026-12-14 定向修复 | 实现 | 本轮 Agent 自测 | 模型/Agent 复评（独立于实现者） | 正式验收 |
|---|---|---|---|---|
| 双候选与基线预检分离、V 报告语义、测试平台与跳过条件 | 已完成 | 回归、真实 NTFS CLI 和全量已运行，真实符号链接因权限跳过 | 待复评 | 待用户审阅与验收 |

## 验证记录

| 验证声明 | 结果 | 证据等级 | 依据 |
|---|---|---|---|
| 首个 fixture 的模型/Agent 审查（独立于实现者），`bda5565` | 定向 10 项通过。全量 151 PASS、0 FAIL、1 SKIP。模型/Agent CLI 子进程复验确认哈希和原因顺序 | 历史存档 | 原始审查副本在 `docs/reviews/FIRST_FIXTURE_REVIEW.md`，精确历史复算依赖外部临时脚本与材料 |
| 文档同步本机复跑，`f713bd6` | Windows/NTFS、Python 3.11.9 x64、pytest 9.2.0。`python -m pytest -q`，151 PASS、0 FAIL、1 SKIP。当前账号创建符号链接返回 `WinError 1314` | 历史存档 | 原始命令与结果在历史记录，复算材料位于 `C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py` 及其重建目录 |
| 中英文 README 快速开始命令 | 两份 PowerShell 示例一致，基线保存成功，`verify` 退出 `2` 并输出 `DIFFERENCES + UNKNOWN` JSON 报告 | 当前可复算 | 命令和输入构造在两份 README 内，需 Windows/NTFS 环境 |
| 首轮 V Gate 历史实现自测及 Kimi 的模型/Agent 审查（独立于实现者） | 两份记录均为定向 56 通过、全量 178 通过 / 1 跳过。2026-12-14 在已校验源码快照上复跑得到相同计数 | 历史存档 | 复算依赖 `replay.py` 与 `C:\Temp\apriv-vgate-start-ab497f1ecf6c4f0ba7db133f5b9509a4` 快照 |
| F1 / F3 / F4 历史实现自测 | 定向 48 通过，2 项未选。全量 195 通过 / 1 跳过。2026-12-14 在已校验源码快照上复现 | 历史存档 | 复算依赖 `replay.py` 与 `C:\Temp\apriv-f5-f6-start-39daca4706234aed9811bfb156ea0ad8` 快照 |
| F5 / F6 历史实现自测 | 定向 28 通过，28 项未选。全量 201 通过 / 1 跳过。2026-12-14 在已校验源码快照及本轮开工工作树分别复现全量 | 历史存档 | 复算依赖 `replay.py` 与 `C:\Temp\apriv-doc-repair-start-f7e9d1f1c6174fed9e23be15f0ddb572` 快照 |
| 文档完整性模型/Agent 审查（独立于实现者），2026-12-13 | 审查者实跑全量 201 通过 / 1 跳过及 README 快速开始。核查范围为当时的文档和指定复现 | 历史存档 | 原文见外部档案 `stage1\reviews\DOC_COMPLETENESS_REVIEW_2026-12-13.md` §8，当前仓库没有该次原始运行材料 |
| GitHub Actions `Windows CI #1`，`f713bd6` | 公开 API 只能提供运行、测试和产物步骤的元数据。详细日志返回 HTTP 403，JUnit 下载接口返回 401，云端用例计数、SKIP 原因和实际版本无法复核 | 不可核验声明 | 原始云端日志与 JUnit 当前不可取得，保留公开 API 元数据 |
| 2026-12-14 定向修复的 Agent 自测 | Windows 11 x64 build 26200，NTFS，Python 3.11.9，pytest 9.2.0。定向 73 通过 / 1 跳过，相关模块 198 通过 / 1 跳过，全量 217 通过 / 0 失败 / 1 跳过。唯一 SKIP 是真实符号链接创建 `WinError 1314` | 历史存档 | 原计数保留于本历史记录，精确复算使用 `C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py` 及外部临时材料 |
| 2026-12-15 测试拆分后的 Agent 自测 | `tests/test_fs_adapter_portable.py` 为 3 通过。定向 77 通过 / 1 跳过 / 98 未选，相关模块 198 通过 / 1 跳过，全量 217 通过 / 1 跳过。唯一 SKIP 是真实符号链接创建 `WinError 1314` | 当前可复算 | 当前仓库的测试模块和命令可重跑，完整命令、收集差异与 JUnit 位置见 [本轮记录](reviews/EVIDENCE_PLATFORM_FIX_2026-12-15.md) |
| 2026-12-15 F7 报告 schema 与字段校验 | `tests/test_report_schema.py` 92 通过；全量 309 通过 / 0 失败 / 1 跳过。唯一 SKIP 仍为真实符号链接创建 `WinError 1314`。真实 pipeline 的 V Gate、诊断 MATCH、诊断 DIFFERENCES 报告均通过 schema；合成合法 PASS / DRIFT 通过，非法 comparison、原因关系、类型和记录组合被拒绝；已覆盖已执行 DIFFERENCES 且无 T 类原因必须为 DRIFT（含 P 原因保留和 `coverage_gap` 场景）。非 editable 安装到独立临时虚拟环境后，从安装包读取 schema 并运行 `tests/test_report_schema.py` 得 92 通过，无 `FileNotFoundError` | 当前可复算 | 当前仓库的 schema、校验模块和测试可重跑；非 editable 安装命令与结果见 [F7 记录](reviews/F7_REPORT_SCHEMA_2026-12-15.md) |
| 2026-12-15 F7 Qwen 审查后的加固 | Windows 11 x64 / NTFS，Python 3.11.9，pytest 9.2.0。`tests/test_report_schema.py` 100 通过；全量 318 通过 / 0 失败 / 1 跳过。唯一 SKIP 为真实符号链接创建 `WinError 1314`。生产路径自校验、`validate-report` CLI、未知 schema 关键字 fail-closed、`importlib.resources` 唯一读取机制均有回归。非 editable 安装到新临时虚拟环境后，schema 测试 100 通过，无 `FileNotFoundError` | 当前可复算 | 当前仓库命令和材料可重跑，命令与结果见 [F7 记录](reviews/F7_REPORT_SCHEMA_2026-12-15.md) 的“Qwen 审查后的加固”节 |
| 2026-12-15 Linux / Ubuntu CI 状态 | 新增 `.github/workflows/ubuntu-ci.yml`（`ubuntu-latest`、Python 3.11 x64、`pip install ".[test]"`、全量 pytest、保留 JUnit XML）；尚未取得 GitHub 运行结果，状态为待运行/待核验。已知外部审查记录 Linux 实跑 135 passed / 175 skipped / 0 failed，来源为 Qwen 外部审查，本轮未在本机复跑，不作为本机或新 Ubuntu CI 的通过证据 | 历史存档（外部记录） | 外部审查结果非本轮本机复跑；工作流配置在当前仓库可见，CI 运行后另记 |

[GitHub Actions 运行记录](https://github.com/fulingfufu/apriv/actions/runs/49111621514) · [CI 实施与本地日志](reviews/CI_IMPLEMENTATION_REPORT.md)

## 已知限制与待核验事项

- 自定义 Policy 加载与校验、可信 `PASS` / `DRIFT` 和通用分类验收矩阵仍待实现。可信判定依赖可复核的基线保护与所需可信维度，PASS 还需完整覆盖及适用的独立性、静止性证据。`MANIFEST.md` §8.1 将可核验的持续保护机制列为后续设计。 [判定路径与待裁定项](reviews/TARGETED_FIX_2026-12-14.md)
- **F7** `apriv-report/0.1` 的结构 schema 和校验入口已实现：`src/apriv/apriv-report-0.1.schema.json` 作为包数据随安装包分发，`src/apriv/report_schema.py` 仅通过 `importlib.resources` 读取并通过 `setuptools.package-data` 打包，覆盖 `MANIFEST.md` §11 的字段、必填项、枚举、差异/覆盖记录槽位、comparison 组合、PASS/UNKNOWN/DRIFT 原因关系、§11.2 顺序和已执行 comparison 的分类规则。生产路径 `verify_workspace` 在返回前自校验并按操作错误失败关闭；`apriv validate-report` 提供第三方 CLI 校验入口（退出码 0/1/2，stdout 字段 `valid`/`errors`）。schema 关键字采用显式白名单，未知关键字（如 `contains`、`dependentRequired`）加载或校验前 fail-closed。`evidence.baseline.manifest` 为对象或 `null`，`evidence.observed.manifest` 为对象；`evidence.baseline.record` 保持对象约束，`evidence.policy_instance` 仍完全开放。Ubuntu CI 已配置但运行结果待核验。语义边界仍包括：可信 PASS/DRIFT 的完整前置条件与策略深层一致性、嵌入 Manifest/Baseline Record 的完整内部校验、完整 `evidence` 对象及 `evidence.policy_instance` 的字段契约待规范裁定、`metadata_shortcut` 内层类型只做宽松结构约束。校验模块实现 schema 使用的最小 JSON Schema 子集，未引入 `jsonschema` 依赖。当前 CLI 仍只产出诊断 `UNKNOWN`，schema 已接受合法 PASS/DRIFT 结构样本，未实现完整 conformance。
- **F8** `scope_mismatch` 和 `root_mismatch` 只有双 Manifest 向量的证据。普通 CLI 复用基线 scope，当前没有 scope 覆盖的 CLI 接口。0.1.0 允许这一接口边界。 [MANIFEST §4.1](MANIFEST.md#41-scope-fields)
- 末文件删除导致空观测时，`expect_empty_root=false` 的现有 scope 会使采集失败。可保留的重解析点打开失败以 `t=o` 加 `obs` 记录，打开后目标读取或校验失败仍可终止采集。真实符号链接闭环的本机验证受权限限制。ADS 内容与硬链接身份按类别披露为域外，采集器没有逐对象探测。 [MANIFEST §1.3](MANIFEST.md#13-symlink-policy)
- 采集通过前后元数据检查检测部分并发变化。工作区快照一致性和基线存储写边界仍待验证。已有 `empty-tree` 和 `empty-file` 两份哈希向量，其余 fixture 的期望根哈希和完整 conformance runner 待补。 [MANIFEST §12](MANIFEST.md#12-conformance-vectors)

### 模型/Agent 审查（独立于实现者）P3 后续

- **`selected_by` 固定为 `"user"`（本轮不改）。** 这符合当前 CLI 由用户显式选择基线的路径；schema 只能校验该值为允许的字符串枚举，不能证明选择者真实性。未来若支持 Host 选择，需要提供实际选择者，不伪造 Host 选择路径。 [报告实现](../src/apriv/report.py)
- **符号链接测试跳过过宽。** 已修复，实链用例仅对 `WinError 1314` 跳过。其他文件系统错误及 junction、锁句柄夹具的意外失败保留失败信号。依赖真实采集的适配器、基线及 CLI 测试保留模块级 Windows 条件。`test_case_collision_detection_is_not_filesystem_dependent`、`test_enumeration_layout_offsets_are_pinned` 和 `test_symlink_target_decoder_matches_readlink_semantics` 已移入 `tests/test_fs_adapter_portable.py`，该模块不使用 Windows API。当前本机没有可用的非 Windows 实跑环境；已知外部审查记录 Linux 实跑 135 passed / 175 skipped / 0 failed，本轮未在本机复跑，新 Ubuntu CI 待运行/待核验。 [修复与原报告核对](reviews/TARGETED_FIX_2026-12-14.md)

### 未决规范问题

1. **C/I 的 `meets` 运算。** 现行规范不为 C/I 定义全序，C3 不证明 C2。门槛满足关系仍待定义，当前 CLI 的两轴均为 `UNKNOWN`。 [SPEC §6.6](SPEC.md#66-independence-has-two-axes) · [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
2. **结构化时间源声明的失败原因。** MANIFEST §10.4 第 11 项缺少结构声明失败的对应 token。当前 Manifest 字段结构由候选校验检查，通用报告出口仍待裁定。 [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
3. **`time_source_outside_boundary_required: false` 的含义。** 边界内时间源是否及如何支持 freshness、quiescence 仍待裁定。内置默认实例使用 `true`。 [POLICY §2](POLICY.md#2-fields) · [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
4. **存在但无法解析的 `record.json`。** 当前实现按操作错误退出，规范需明确该类输入的出口。 [基线读取实现](../src/apriv/baseline.py) · [SPEC §9](SPEC.md#9-verification-model)
5. **`evidence` 的规范地位。** MANIFEST §11.6 描述了候选证据，但完整对象及 `evidence.policy_instance` 的字段契约待定义。 [MANIFEST §11.6](MANIFEST.md#116-scope-and-candidate-references)
6. **关联的产品设计。** 上述问题引出的跨域原因映射和报告完整校验仍需产品决策，按独立事项评估。来源见外部档案 `stage1\reviews\DOC_COMPLETENESS_REVIEW_2026-12-13.md` 第 7 节。

## 文档入口

- 历史模型/Agent 审查、实验原始证据与决策记录存于项目外部档案 `F:\APRIV-archive`（入口为其中的 `INDEX.md`），不是仓库内容。
- 中英文 README 提供相同的 PowerShell 示例、输入输出路径、退出码和 CI 入口。 [中文](../README.zh-CN.md) · [English](../README.md)
- 规范文档的实现状态栏指向本页。阶段 1 模型/Agent 审查及六阶段流程的原文存于项目外部档案：`stage1\handoffs\SESSION_HANDOFF_2026-12-11.md`、`stage1\reviews\kimi-stage1-final.md`。
- 2026-12-14 的文档一致性修复已收入 `99b1e85`，其审查结论和历史工作区快照见原记录。 [文档修复](reviews/DOC_REPAIR_2026-12-14.md)
- 2026-12-14 定向核查的代码、测试、档案 SHA-256 与本轮实测见新增记录。 [定向核查与修复](reviews/TARGETED_FIX_2026-12-14.md)
- 2026-12-15 F7 报告 schema、字段覆盖、非法组合测试、待裁定字段与 Qwen 审查后的加固见现有记录。 [F7 报告 schema 与校验](reviews/F7_REPORT_SCHEMA_2026-12-15.md)
- Windows 平台研究记录由独立研究线维护。 [研究进度](../research/windows/PROGRESS.md)
