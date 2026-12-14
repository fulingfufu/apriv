# APRIV 定向核查与修复记录

2026-12-14（Asia/Shanghai），执行者 Astra 6.3。范围为 Qwen 提出的三个问题、相关回归和历史测试证据。实施与本机 Agent 自测已完成，模型/Agent 复评（独立于实现者）和用户正式验收待进行。

2026-12-15 注：本记录所述上一轮工作后来提交为 `6573523`。以下原始计数和结论保持不变。

## 执行前 Git 状态

仓库 `F:\APRIV\apriv`。任务给出的 `37230329f7399ffaf690bdab923ff1f8f34e0986` 是实际 HEAD 的父提交。`99b1e85` 已收入 V Gate 后续实现、测试和前一轮文档修复。执行前 `git diff --cached --stat` 与 `git diff --stat` 均无输出。`git status --branch --untracked-files=all` 显示工作树干净，暂存区和未跟踪列表均为空。

```text
# branch.oid 99b1e855160bebddc614fd89747904cf7843b0bb
# branch.head main
# branch.upstream origin/main
# branch.ab +0 -0
```

仓库初始工作树全量实跑为 201 通过、0 失败、1 跳过。裸 `3723032` 的隔离复跑为 151 通过、0 失败、1 跳过。下文的实现结论按实际工作树记录。

## 1. `comparison_blockers` 与单侧候选

| 任务中的原判断 | 开工时实测 | 结论与修复 |
|---|---|---|
| `observed is None` 时用 `supported` 代替右侧，并可能返回 `schema_mismatch` | 有效基线单侧返回空集合。外来 schema 或 domain 单侧返回 `schema_mismatch`。只有观测时抛 `AttributeError`。两份候选实际 header 不同时均返回 `schema_mismatch` | 确认泛用 helper 混用了缺输入和适配器预检。CLI 在已读基线阻止采集时走适配器兼容性检查，该分支的 token 符合 §10.3.3。将两个调用路径分离 |

[比较实现](../../src/apriv/compare.py) 中 `comparison_blockers` 需要两份候选，缺任一侧时抛 `ComparisonError`。存档基线不可读与采集未产出 Manifest 都走操作错误出口，按 SPEC §9、MANIFEST §2.4 和 §10 不生成验证报告。B/O 候选即使带有不合法字段仍可检查可用声明。显式缺字段或字段无效由 `invalid_manifest` 表达，两个可用 header 确有差异由 `schema_mismatch` 表达。

[验证入口](../../src/apriv/verify.py) 在已读基线无法通过本地校验、因而未启动采集时调用 `baseline_precheck_blockers`。此处以适配器的预期 `schema` / `domain` 检查公开声明。外来基线的 `schema_mismatch` 保留，其 `evidence.observed` 和观测引用值仍为空，`limitations` 说明检查对象是适配器 profile。两侧都存在时，从两份候选取值。§10.3.3 允许逐侧诊断的算法、无效结构和碰撞继续收集。

定向纯 Manifest 向量覆盖单侧 B、单侧 O、真实 schema 差异、真实 domain 差异和一致。单侧向量分别用受支持及外来 profile。另有无效 header、两份同一外来声明、无法解析的基线与适配器预检用例。操作错误的 CLI 回归保留。

## 2. V Gate 的原因和报告语义

任务质疑 `quiescence`、`control_level` 等出现在 V 门报告。开工时 `verify_workspace` 先收集原因，仅在 V 原因集合为空时调用 join，`classify_default` 将它们排在适用的 T、P 原因前。MANIFEST §10.1、§10.3.2–§10.3.4 和 §11.2 要求保留适用原因并排序。C/I 或全工作区静止性缺实证即可判定相应 PASS 要求未满足。

| 类别 | 作用与报告边界 |
|---|---|
| V | `invalid_manifest`、`schema_mismatch`、`root_mismatch`、`hash_algorithm`、`scope_mismatch`、`ambiguous` 阻断 join。实际命中的 V 原因在 `limitations` 单独列出 |
| T | 阻断可信判定。默认路径常见原因是 `integrity_reference`、`unsigned_baseline` 和 `baseline_dimension:<name>`。join 完成才标 `diagnostic_only: true` |
| P | 阻断 PASS。适用的 `control_level`、`isolation_level`、`quiescence` 保留。`coverage_gap` 只从 join 记录派生 |

确认的缺陷在报告表达。此前 `limitations` 泛称前置条件阻断，读者需另查规范才能区分真正的阻断原因。现报告明确录入 V 阻断、T/P 要求、未评估的覆盖、差异与不变量满足情况。保留 `result_reason`、`result_reasons`、采集问题、原声明和候选证据。V 报告的 `comparison.performed` 为 `false`，两个记录数组为空，`diagnostic_only` 为 `false`，`comparison.outcome` 为 `NOT_PERFORMED`。`invariant_set.applied` 在本地报告中保留已选比较基准，检查执行状态由 `comparison.performed` 表达。通用机器报告如需为不变量增加专门的未执行状态，可在既有字段旁加显式状态，或在新 schema 中为 `applied` 定义可空值。前者涉及字段兼容，后者涉及消费者迁移，待产品裁定。 [报告](../../src/apriv/report.py) · [分类](../../src/apriv/classify.py)

已有 V 回归增加了全序、主原因、仅 V 阻断说明、空记录、未评估范围及适配器预检说明的断言。含 `obs` 的双候选复合向量仍保留采集问题，`coverage_gap` 原因由实际 join 方可产生。测试以失败哨兵验证 V 门没有调用 join。

## 3. 可信判定的可达性

| 路径 | 当前输出 |
|---|---|
| 没有选定可读基线，采集失败，或 join 操作异常 | CLI 退出 `1`，无报告 |
| 适用 V 原因 | `UNKNOWN / NOT_PERFORMED`，CLI 退出 `2` |
| join 完成，有或无差异，有或无覆盖缺口 | `MATCH` 或 `DIFFERENCES`，T 门保持诊断性 `UNKNOWN`，CLI 退出 `2` |
| 在分类器探针中注入没有 T 阻断的评估 | 四种 join 组合均抛 `AprivError`，可信分支尚未实现 |

当前只运行完整内置 `apriv-default`。它要求受保护完整性引用和已建立的必要维度。`assess_default_policy` 从本地重算和已验证记录至多得到声明，始终将 `integrity` 与 `completeness` 记为 `not_established`。MANIFEST §8.1 也约束 0.1.0 不能将 `integrity` 记为 `established`。因此两种 join 结果都是诊断信息。规范 §10.3 至 §10.4 的可信 verdict 仍是验收目标。覆盖缺口始终阻断 PASS，可信证据支持的差异可以在披露其他覆盖缺口的同时判为 DRIFT。

宽松 Policy 路径尚未实现，`capture --policy-id` 记录来源。`verify` 没有自定义 Policy 入口，分类器也没有可信结果出口。POLICY §7 的 `self-check` 示例仍要求完整性、完整覆盖、C/I 和经实证的静止性。本轮固定现有 fail-closed 行为并同步状态。后续可继续以诊断闭环作为 0.1.0 的交付能力，或另行批准可信判定设计。后者需要确定持续保护与证据验收机制，完成自定义 Policy 校验和通用分类，并验证可信结论所依赖的条件。 [开发原则](../PRINCIPLES.md) · [Policy](../POLICY.md) · [进度](../PROGRESS.md)

## 历史测试证据与平台

历史环境为 Windows x64 / NTFS、Python 3.11.9、pytest 9.2.0。首轮、F1 / F3 / F4、F5 / F6 的原命令与计数见外部档案各自的验证节。前两阶段的产物可从下一轮的起始快照还原。以 `git show <rev>:<path>` 导出测试所需的 tracked 文件，叠加 `files.json` 核对过 SHA-256 的快照文件，指向副本的 `src` 并确认实际导入位置。每组在新目录使用相同解释器运行，保留命令、日志和 JUnit。精确重建及选例命令实际位于 `C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py`，该脚本和快照目录不在仓库，也不在 `F:\APRIV-archive`。

可从仓库根目录调用以下命令重建历史目录。命令依赖上述外部临时脚本和三个快照目录，不能只凭当前仓库独立复算。

```powershell
& .\.venv\Scripts\python.exe C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py
```

| 历史来源或重建基线 | 原记录的证据级别 | 证据等级 | 复算依赖 | 本轮实际复跑通过 / 失败 / 跳过 |
|---|---|---|---|---|
| `7ce9426` / `bda5565` | 首个 fixture 独立审查 §4 实跑，分别记 145 / 1 和 151 / 1 | 历史存档 | 外部历史复跑脚本 `C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py` 及快照/重建目录 | 全量 145 / 0 / 1 与 151 / 0 / 1。`bda5565` 定向 10 / 0 / 0 |
| `f713bd6` / 裸 `3723032` | 本地 CI 日志与文档同步，另有 Kimi 初审在旧代码实跑 151 / 1 | 历史存档 | `replay.py` 及 `C:\Temp\apriv-ci-eb84875-local\apriv-pytest.xml`；该 XML 可读出 152 条、0 错误、1 跳过 | 两者全量均为 151 / 0 / 1 |
| 首轮 V Gate，叠加 `apriv-vgate-start-ab497f1ecf6c4f0ba7db133f5b9509a4` | Agent 自测报告，同时有独立 Kimi 复跑 §6.1 | 历史存档 | Agent 自测记录与 Kimi 的模型/Agent 审查；`replay.py` 与 `C:\Temp\apriv-vgate-start-ab497f1ecf6c4f0ba7db133f5b9509a4` | 全量 178 / 0 / 1，定向 56 / 0 / 0 |
| F1 / F3 / F4，叠加 `apriv-f5-f6-start-39daca4706234aed9811bfb156ea0ad8` | 历史 Agent 自测 | 历史存档 | `replay.py` 与 `C:\Temp\apriv-f5-f6-start-39daca4706234aed9811bfb156ea0ad8` | 全量 195 / 0 / 1，定向 48 / 0 / 0，另有 2 项未选 |
| F5 / F6，叠加 `apriv-doc-repair-start-f7e9d1f1c6174fed9e23be15f0ddb572` | 历史 Agent 自测及文档独立审查另行实跑。后者以 `-q -o addopts= -p no:cacheprovider` 在 D: 临时目录执行，范围见该报告 §8 | 历史存档 | `replay.py` 与 `C:\Temp\apriv-doc-repair-start-f7e9d1f1c6174fed9e23be15f0ddb572` | 全量 201 / 0 / 1，定向 28 / 0 / 0，另有 28 项未选。相关模块 79 / 0 / 0。快照的产品源、测试、向量及 `pyproject.toml` 与开工工作树逐字节一致 |

“原记录的证据级别”列保留原表文字；新增的“证据等级”和“复算依赖”两列属于本轮补充，不替换原记录。

以上历史复跑由本轮实施者执行，证据等级为历史存档。各次全量跳过来自真实符号链接创建的 `WinError 1314`。旧文档修复记录的静态校验属于原报告范围。本轮重建用 C: 测试临时目录，复现源码与测试计数。指定旧宿主状态和云端作业本身保留为历史证据。

逐份读取 `F:\APRIV-archive\stage1\reviews` 的 7 个归档文件。每份实际 SHA-256 和字节数均与 `ARCHIVE-MANIFEST.json` 的 `sha256`、`sha256_archive`、`bytes` 匹配，且与归档前副本 `C:\Temp\apriv-doc-repair-start-f7e9d1f1c6174fed9e23be15f0ddb572\docs\reviews` 的字节及快照索引匹配。对应关系如下。

| 归档文件 | SHA-256 |
|---|---|
| `kimi-stage1-final.md` | `7318714b4a80d2b78d5bf0793e24e91af05c180461e24dce975a07628065236d` |
| `KIMI_INDEPENDENT_AUDIT_2026-12-13.md` | `44177a1eb78c729e5873929646732104a90a70e38f4b1a4b18e31caddbf1c6a7` |
| `KIMI_V_GATE_UNKNOWN_INDEPENDENT_REVIEW.md` | `1bafeff931ff21c10c38146d8ae0cf79f18acfdfa1f67f489ea3bac76fea1449` |
| `V_GATE_UNKNOWN_REPORT_FIX.md` | `2f89e53588741feae47ee83a7a6cba7f3b8928082db9b7bd4747fe5f50e84283` |
| `V_GATE_UNKNOWN_F1_F3_F4_FIX.md` | `88976e7c4af6cf2d074c5edb02d5d0fed4cadd42dc99764c69a3a70d63102fb5` |
| `V_GATE_UNKNOWN_F5_F6_FIX.md` | `6e90cb48c31e11e44f390becbfff8d3c57b2230031a97b2ebd96cd52ab55971a` |
| `DOC_COMPLETENESS_REVIEW_2026-12-13.md` | `ccf567c59a375f53ddd8ea48f134ab847257d68dc8fc3340675338cd90b19ac2` |

GitHub `Windows CI #1` 在 2026-12-13 对 `f713bd6` 使用 `windows-2025`。公开 API 只能确认 run `49111621514`、job `151072486430`、测试和上传步骤的元数据。产物 `16674684637` 的公开摘要与 CI 实施报告一致。云端日志接口返回 HTTP 403，JUnit 下载接口返回 401。云端用例计数、跳过原因、镜像与解释器实际补丁版本当前无法复核，因此该行属于不可核验声明。本机日志与云端元数据单独留存。 [CI 实施报告](CI_IMPLEMENTATION_REPORT.md)

Windows 适配器、基线和真实采集 CLI 测试已加平台条件。`tests/test_fs_adapter.py` 保持模块级 Windows skip，纯逻辑用例 `test_case_collision_detection_is_not_filesystem_dependent`、`test_enumeration_layout_offsets_are_pinned` 和 `test_symlink_target_decoder_matches_readlink_semantics` 已移入 `tests/test_fs_adapter_portable.py`。本机没有可用 WSL 发行版，非 Windows 执行结果未验证。真实符号链接测试只对 `WinError 1314` 执行 SKIP。测试注入 1314、3 和 5，分别验证缺特权跳过和其他异常原样传出。junction、独占句柄与注入 reparse point 的夹具失败保留失败信号。`_rename_with_retry` 的暂态重试在超时后重新抛错，保留原测试行为。

## 本轮实测

Windows 11 x64 build 26200（`10.0.26200`），工作区 `F:` 和测试临时目录 `C:\Temp` 均为 NTFS。PowerShell 7.7.0，Git 2.54.0.windows.1，仓库 `.venv` 中 Python 3.11.9 x64、pytest 9.2.0，导入 `F:\APRIV\apriv\src\apriv`。运行参数与选例如下，实跑用 `--junit-xml` 记录 XML，并用独立 `--basetemp` 保存本轮测试用文件，均位于 `C:\Temp\apriv-targeted-20261214-fc1fecf1`。

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$aprivPytest = @('-m', 'pytest', '-q', '-p', 'no:cacheprovider')
.\.venv\Scripts\python.exe @aprivPytest tests/test_compare.py tests/test_verify.py tests/test_fs_adapter.py `
    -k 'test_compare or test_verify or symlink_setup or symlink_and_dangling'
.\.venv\Scripts\python.exe @aprivPytest tests/test_compare.py tests/test_verify.py tests/test_fs_adapter.py `
    tests/test_manifest.py tests/test_baseline.py tests/test_cli.py
.\.venv\Scripts\python.exe @aprivPytest
```

| 运行 | 通过 | 失败 | 错误 | 跳过 | 未选 | 退出 |
|---|---:|---:|---:|---:|---:|---:|
| 定向 | 73 | 0 | 0 | 1 | 102 | 0 |
| 相关模块 | 198 | 0 | 0 | 1 | 0 | 0 |
| 全量 | 217 | 0 | 0 | 1 | 0 | 0 |

### 真实 NTFS CLI 输入和输出

从新目录运行 `capture`，选定 `record.json`，再用独立 `python -m apriv verify` 子进程验证。采集退出 `0`。`payload/state.bin` 用 `alpha\n` 和 `omega\n` 两组 6 字节，实测报告中的内容哈希分别为 `sha256:b6a98d9ce9a2d9149288fa3df42d377c3e42737afdcdaf714e33c0a100b51060` 和 `sha256:3eeb0cea8bf176427633a47a62ee8c813844d574d48554a0d715e12dcbbaeda6`，以 `hashlib` 独立复算。

| 输入 | 退出与报告 |
|---|---|
| 原始字节未改 | `2`，`MATCH + UNKNOWN`，`diagnostic_only: true`，0 差异 / 0 缺口 |
| 同尺寸改写 | `2`，`DIFFERENCES + UNKNOWN`，`diagnostic_only: true`，1 条 `CONTENT_CHANGED` / 0 缺口 |
| 同尺寸改写后持有文件字节锁 | `2`，`MATCH + UNKNOWN`，`diagnostic_only: true`，0 差异 / 1 条 `COVERAGE_GAP`，保留 `obs: io_error` |
| 已读基线改为 `schema: apriv-manifest/9.0` | `2`，`NOT_PERFORMED + UNKNOWN`，主因 `schema_mismatch`，适配器兼容性说明。0 差异 / 0 缺口，观测为空 |
| 已读基线根哈希改为 `sha256:` 加 64 个 `0` | `2`，`NOT_PERFORMED + UNKNOWN`，主因 `invalid_manifest`。0 差异 / 0 缺口，观测为空 |
| 所选记录缺失或观测根缺失 | `1`，stdout 0 字节，stderr 分别说明无法解析记录引用与根路径无法钉住 |

标准已完成比较的原因顺序为 `integrity_reference`、`unsigned_baseline`、`baseline_dimension:capture_context`、`baseline_dimension:completeness`、`baseline_dimension:integrity`、`baseline_dimension:provenance`、`baseline_dimension:relevance`、`control_level`、`isolation_level`、`quiescence`。锁定场景在 `control_level` 之前记录 P 类 `coverage_gap`。两条 V 路径在标准序列前置各自的 V token。原始 stdout、stderr、复算摘要及 CLI 脚本存于 `C:\Temp\apriv-targeted-20261214-fc1fecf1` 的 `cli-fixture` 与 `cli_fixture.py`。

## 文件、文档与交付状态

| 文件 | 本轮修改 |
|---|---|
| `src/apriv/{compare,verify,report}.py` | 分离双候选和基线预检，明确报告中的阻断原因与未评估项 |
| `tests/test_compare.py` | 13 个新增用例，覆盖输入、header、适配器预检和默认分类四组合 |
| `tests/test_verify.py` | 加强既有 V Gate 原因、顺序、证据和报告结构断言 |
| `tests/{test_baseline,test_cli,test_fs_adapter}.py` | Windows 平台条件、夹具失败及跳过边界，新增 3 个权限处理用例 |
| `docs/{SPEC,SPEC.zh-CN,MANIFEST,POLICY}.md` | 两版 SPEC 对齐实现状态和报告语义，域规范与 Policy 对齐 V/T/P 与可信判定前提 |
| `docs/{PRINCIPLES,PROGRESS}.md` | 记录可信能力边界、历史与当前测试、工作树及验收状态 |
| `README.md`、`README.zh-CN.md` | 平台与 NTFS 测试临时目录要求 |
| `docs/reviews/TARGETED_FIX_2026-12-14.md` | 本记录 |

中英文 SPEC 编号和本轮变更位置逐项对照，README 的测试条件同步。核对 `V_REASON_ORDER`、Policy 实例及报告断言与规范，并执行 `git diff --check`。既有审查文件与外部档案按原样保留。

尚待用户裁定或后续验证的部分包括可信判定的证据机制、通用报告的结构化未评估状态、正式 report schema 与完整 conformance。真实符号链接需要具备创建权限的 Windows 运行环境。非 Windows 实跑和云端详细测试证据仍待核验。本轮实现与本机自测的验收记录见 [PROGRESS](../PROGRESS.md)。

交付时 `HEAD` 与本地 `origin/main` 均为 `99b1e855160bebddc614fd89747904cf7843b0bb`，暂存区为空。`git status --short --branch --untracked-files=all` 如下。

```text
## main...origin/main
 M README.md
 M README.zh-CN.md
 M docs/MANIFEST.md
 M docs/POLICY.md
 M docs/PRINCIPLES.md
 M docs/PROGRESS.md
 M docs/SPEC.md
 M docs/SPEC.zh-CN.md
 M src/apriv/compare.py
 M src/apriv/report.py
 M src/apriv/verify.py
 M tests/test_baseline.py
 M tests/test_cli.py
 M tests/test_fs_adapter.py
 M tests/test_verify.py
?? docs/reviews/TARGETED_FIX_2026-12-14.md
?? tests/test_compare.py
```
