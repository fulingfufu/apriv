# APRIV F7：报告 schema 与全量字段校验记录

2026-12-15（Asia/Shanghai）。本记录覆盖 F7 首轮实现及其同日修复轮。工作只做报告格式契约与校验：不 commit、不 push、不回退已有修改，不修改 `report.py`、`classify.py`、`compare.py` 的字段语义、字段集合、原因排序、CLI 输出或退出码，不实现可信 PASS/DRIFT、conformance runner 或 Linux/VM 支持，不修改 `research/windows/PROGRESS.md`。

## 起点与工作树

- 仓库：`F:\APRIV\apriv`，分支 `main`。F7 首轮开工时 `HEAD` 为 `03b743cdfd312227011bdce6eb5bf662e3fc33e4`（短哈希 `03b743c`），当时与本地 `origin/main` 同点。该轮修复后来提交为 `01d1cd3`；后续加固轮起点与交付时工作树快照见文末“Qwen 审查后的加固”；本次文档同步后的当前状态基准见 [PROGRESS](../PROGRESS.md) 顶部。
- F7 首轮开工时 `git status --short --untracked-files=all` 与 `git diff --stat` 均无输出；首轮基线测试为 Windows 11 x64 / NTFS / Python 3.11.9 / pytest 9.2.0 全量 `217 passed, 1 skipped`，唯一 SKIP 为真实符号链接创建 `WinError 1314`。
- 修复轮在同一未提交工作树上继续，未回退或重写既有 F7 文件。当前 `.venv` 为 editable 安装，首轮本地全量为 `301 passed / 1 skipped`，但不能覆盖非 editable 安装读取 schema 的路径。
- 环境 `.venv` 中未安装 `jsonschema`（`ModuleNotFoundError: No module named 'jsonschema'`）。两轮均未新增第三方依赖，校验器使用标准库实现 schema 所需的最小 JSON Schema 结构子集。

## 一、实际修改

### 新增与移动文件

- `src/apriv/apriv-report-0.1.schema.json`：`apriv-report/0.1` 的正式 JSON Schema（Draft 2020-12），唯一权威文件。首轮曾放在 `conformance/apriv-report-0.1.schema.json`，修复轮移入 `apriv` 包内作为 package data，仓库和包内不保留重复 schema。
- `src/apriv/report_schema.py`：无第三方依赖的校验入口。通过 `importlib.resources.files("apriv")` 读取包内 schema，再校验结构、§11.2 原因顺序、`result_reason` 与首项关系、原因类别与 comparison/result 组合及已执行 comparison 的分类规则。公开入口为 `validate_report(report)`、`report_errors(report)`、`load_schema()`、`SCHEMA_PATH` 和 `ReportSchemaError`。
- `tests/test_report_schema.py`：92 个用例（含参数化），覆盖真实 pipeline 报告、合成合法 PASS/DRIFT、非法报告、分类规则和 evidence 外层类型。
- `docs/reviews/F7_REPORT_SCHEMA_2026-12-15.md`：本记录。

### 修改文件

- `pyproject.toml`：新增 `[tool.setuptools.package-data]`，配置 `apriv = ["apriv-report-0.1.schema.json"]`，保证非 editable 构建的 wheel 包含 schema。
- `src/apriv/report_schema.py`：schema 改为包内相对读取，并新增已执行 comparison 的分类校验规则。
- `src/apriv/apriv-report-0.1.schema.json`：收紧 `evidence.baseline.manifest` 与 `evidence.observed.manifest` 的外层类型。
- `tests/test_report_schema.py`：更新 schema 路径断言，新增分类规则与 evidence 类型回归。
- `docs/MANIFEST.md` §11：更新 schema 路径和打包/读取说明，说明分类校验与 evidence manifest 外层类型边界。
- `docs/PROGRESS.md`：更新报告实现行、验证记录、F7 状态及非 editable 安装验证结果。

`SPEC.md`、`README.md`、`README.zh-CN.md` 无需更新，未修改。`src/apriv/report.py`、`src/apriv/classify.py`、`src/apriv/compare.py`、既有测试、`docs/SPEC.md`、`docs/POLICY.md`、`research/windows/PROGRESS.md` 均未修改。

## 二、修复轮三项内容

### 1. 非 editable 安装时 schema 可读取

- 问题：首轮使用 `Path(__file__).resolve().parents[2] / "conformance" / ...`，editable 安装指向仓库根目录可工作，但非 editable 安装时 `conformance/` 不在 wheel 中，`load_schema()` 会抛出 `FileNotFoundError`。
- 修复：将唯一 schema 移入 `src/apriv/apriv-report-0.1.schema.json`；`load_schema()` 改用 `importlib.resources.files(__package__).joinpath(SCHEMA_NAME).read_text(encoding="utf-8")`；`pyproject.toml` 通过 `[tool.setuptools.package-data]` 将该文件纳入 `apriv` 包数据。
- 同步：`SCHEMA_PATH` 指向 `Path(__file__).resolve().with_name("apriv-report-0.1.schema.json")`；测试断言其位于已安装 `apriv.report_schema` 模块同目录并实际存在；`docs/MANIFEST.md` 链接改为 `../src/apriv/apriv-report-0.1.schema.json`。
- 已验证非 editable 安装后的 `apriv.__file__` 指向临时虚拟环境 site-packages，schema 路径为 `C:\Temp\apriv-f7-noneditable-20261215\venv\Lib\site-packages\apriv\apriv-report-0.1.schema.json`，schema 测试 92 项全部通过。

### 2. “已执行且有差异、无 T 类原因必须是 DRIFT”分类规则

在 `report_errors()` 的语义校验中增加规则：当 `comparison.performed=true` 且原因集合中无 T 类原因时：

- `discrepancies` 非空 ⇒ `result` 必须为 `DRIFT`；
- `discrepancies` 为空且 `coverage_gaps` 非空 ⇒ `result` 必须为 `UNKNOWN`；
- 两者都为空 ⇒ 保持现有 PASS/P 规则，不重复或放宽。

这使以下原本会被接受的非法报告被拒绝：`DIFFERENCES` + 无 T + `result=UNKNOWN` + P 类 `control_level`；`DIFFERENCES` + `coverage_gap` + 无 T + `result=UNKNOWN`。同时回归确认 `DIFFERENCES` + 无 T + P 类原因 + `DRIFT` 仍接受（P 原因保留、不阻断 DRIFT），合法 `MATCH` + P 原因 + `UNKNOWN` 和 `MATCH` + `coverage_gap` + 无 T + `UNKNOWN` 不被误伤。

### 3. evidence 中 manifest 外层类型收紧

- `evidence.baseline.manifest` 从任意值收紧为 `object | null`（解析失败允许 `null`）。
- `evidence.observed.manifest` 从任意值收紧为 `object`（`evidence.observed` 为非 `null` 对象时）。
- `evidence.baseline.record` 保持对象约束，不展开内部字段校验。
- `evidence.policy_instance` 保持完全开放，不施加类型或字段约束。
- 新增回归：baseline manifest 为数组、数字、字符串被拒绝，`null` 与对象被接受；observed manifest 为数字、数组、字符串、`null` 被拒绝；baseline record 为数组被拒绝；policy_instance 仍可保持未声明结构。

## 三、Schema 字段覆盖清单

### 顶层字段（全部必填，未知顶层字段拒绝）

`report_schema`（常量 `apriv-report/0.1`）、`report_id`、`apriv_version`、`adapter`、`started_at`、`finished_at`、`time_source`、`scope`、`invariant_set`、`independence`、`policy`、`baseline`、`observed`、`evidence`、`comparison`、`discrepancies`、`coverage_gaps`、`diagnostic_only`、`metadata_shortcut`、`limitations`、`result`、`result_reason`、`result_reasons`。

### 嵌套对象与字段

| 对象 | 覆盖字段与约束 |
|---|---|
| `adapter` | `name`、`version` 非空字符串，必填，未知字段拒绝 |
| `time_source` | `kind` ∈ `local`/`external`；`identity`、`resolution`、`deviation` 非空字符串；`trust_boundary` ∈ `inside`/`outside`/`unknown`；全部必填。只覆盖 SPEC §11.1 与 MANIFEST §11.5 已定义字段，未发明额外细节 |
| `scope` | `root_id`、`recovery_point_id` 为非空字符串或 `null`；`include`、`exclude` 为字符串数组或 `null`；`coverage_note` 非空字符串；全部必填 |
| `invariant_set` | `applied` ∈ `domain_default`/`explicit`/`both`；`explicit` 为布尔值；必填 |
| `independence.control` | `declared` ∈ `C0`–`C3`/`UNKNOWN`；`substantiated` ∈ `C0`–`C3`/`UNKNOWN`/`declared_only`/`not_established`/`contradicted`；`invocation_component`、`trigger_component`、`trigger_identity` 为非空字符串或 `null`；`limitations` 为字符串数组；全部必填 |
| `independence.isolation` | `declared` ∈ `I0`–`I2`/`UNKNOWN`；`substantiated` ∈ `I0`–`I2`/`UNKNOWN`/`declared_only`/`not_established`/`contradicted`；`separate_process` 为布尔值或 `null`；`shared_failure_domains` 为字符串数组或 `null`；全部必填 |
| `independence.evaluated_party_write_paths` | 字符串数组，至少 3 项（对应基线存储、证据存储、报告目的地）；必填 |
| `policy` | `policy_id`、`version` 非空字符串；`policy_digest` 匹配 `sha256:` + 64 位小写十六进制；`author.identity` 非空字符串；`author.kind` ∈ `specification`/`user`/`host`/`vendor`/`agent`/`adapter`；`author_relation` ∈ `outside_evaluated`/`host_of_evaluated`/`evaluated_party`/`unknown`；`fields_relied_on` 为非空字符串数组；`limitations` 为字符串数组；全部必填 |
| `baseline` | `baseline_id` 非空；`task_id` 非空字符串或 `null`；`selected_by` ∈ `user`/`host`；`manifest_id`、`root_hash`、`manifest_digest`、`scope_hash` 为 `sha256:` 摘要或 `null`；`validated` 布尔；`record_digest` 为 `null` 或 `{value: 摘要, held_at: external_reference/report}`；`dimensions` 七个维度全部存在且状态 ∈ `established`/`declared_only`/`not_established`/`contradicted`/`not_required`；`integrity_arrangement` ∈ `unprotected`/`protected_outside`/`protected_inside_separated`/`null`；`integrity_arrangement_status` ∈ `declared_only`/`not_established`；全部必填 |
| `observed` | `manifest_id`、`root_hash`、`manifest_digest`、`scope_hash` 为摘要或 `null`；全部必填 |
| `evidence` | 外层允许未知字段；必填 `baseline` 与 `observed`。`baseline` 必填 `status`（`observed`/`declared`/`substantiated`）、`record`（对象，内部不校验）、`manifest`（`object | null`，内部不校验）；`observed` 为 `null` 或对象，对象必填 `status`、`manifest`（`object`，内部不校验）、`collection_issues`（问题项检查已知 `path`/`kind`/`detail` 类型）。`policy_instance` 字段完全开放，不加结构约束 |
| `comparison` | `performed` 布尔；`outcome` ∈ `NOT_PERFORMED`/`MATCH`/`DIFFERENCES`；必填 |
| 差异记录 | `p` 非空；`kind` ∈ `REMOVED_SINCE_BASELINE`/`RESIDUAL`/`TYPE_CHANGED`/`CONTENT_CHANGED`/`LINK_CHANGED`；必填 `p`/`kind`/`baseline`/`observed`。`REMOVED_SINCE_BASELINE` 要求 `observed=null` 且 `baseline` 为条目；`RESIDUAL` 要求 `baseline=null` 且 `observed` 为条目；其余要求两侧均为条目；禁止缺失槽位或空对象条目 |
| 覆盖记录 | 同上形状，但 `kind` 只能为 `COVERAGE_GAP`，`baseline`/`observed` 为条目或 `null`，且两侧不能同时为 `null` |
| 条目槽位 | 已知字段 `p`/`t`/`s`/`h`/`lt`/`obs`/`m` 的类型与枚举；`p`、`t` 必填；`t=f` 要求 `s` 且 `h`/`obs` 二选一；`t=l` 要求 `lt`；未知条目字段拒绝 |
| `metadata_shortcut` | `used` 布尔；`declared_assumption` 字符串或 `null`；`measured_false_negative` 数值、字符串或 `null`；必填 |
| `limitations` | 字符串数组；必填 |
| `result` / `result_reason` / `result_reasons` | `result` ∈ `PASS`/`DRIFT`/`UNKNOWN`；`result_reason` 为已知原因 token 或 `null`；`result_reasons` 为已知原因 token 数组且不重复 |

### 原因 token 集合

Schema 校验的 token 覆盖 MANIFEST §10.3.2、§10.4 与 §11.2：

- V：`invalid_manifest`、`schema_mismatch`、`root_mismatch`、`hash_algorithm`、`scope_mismatch`、`ambiguous`
- T：`invalid_policy`、`integrity_reference`、`unsigned_baseline`、`invariant_set`、`invariant_set_unsupported`、`baseline_dimension:<name>`（七种基线维度名）
- P：`policy_provenance`、`coverage_gap`、`control_level`、`isolation_level`、`quiescence`、`metadata_shortcut`

### 组合关系（schema 与校验器共同覆盖）

- `report_schema` 必须精确等于 `apriv-report/0.1`。
- `comparison` 只允许：`performed=false + NOT_PERFORMED`、`performed=true + MATCH`、`performed=true + DIFFERENCES`。
- `performed=false` 时 `discrepancies` 与 `coverage_gaps` 必须为空。
- `MATCH` 时 `discrepancies` 必须为空；`DIFFERENCES` 时 `discrepancies` 必须非空。
- `NOT_PERFORMED` 时 `result` 必须为 `UNKNOWN`，且 `result_reasons` 至少包含一个 V 类原因；存在 V 类原因时 comparison 不得已执行。
- `PASS`：`result_reasons` 为空、`result_reason=null`、comparison 为已执行的 `MATCH`、无差异/缺口、`diagnostic_only=false`。
- `UNKNOWN`：`result_reasons` 非空且 `result_reason` 等于首项。
- `DRIFT`：comparison 为已执行的 `DIFFERENCES` 且差异非空、`diagnostic_only=false`、不带 V/T 原因；`result_reasons` 为空时 `result_reason=null`，非空时等于首项。
- 已执行 comparison 且无 T 类原因：有差异 ⇒ 必须 `DRIFT`；无差异但有覆盖缺口 ⇒ 必须 `UNKNOWN`；两者都为空时沿用 PASS/P 规则。
- `result_reasons` 无重复，按 MANIFEST §11.2 的 V → T → P 类别顺序及类内固定顺序排列，`baseline_dimension:<name>` 按名字字节序排列。
- `diagnostic_only` 当且仅当 comparison 已执行且存在 T 类原因时为 `true`；`true` 时 `result` 为 `UNKNOWN`。
- `coverage_gap` token 仅当 `coverage_gaps` 非空时出现，且 `coverage_gaps` 非空时必须出现。
- 差异/覆盖记录的 `p` 与任一侧非空条目的 `p` 一致。

## 四、测试覆盖

### 合法报告

- 真实 pipeline（Windows/NTFS CLI）生成的 V Gate `UNKNOWN + NOT_PERFORMED` 报告。
- 真实 pipeline 生成的诊断 `MATCH + UNKNOWN` 报告。
- 真实 pipeline 生成的诊断 `DIFFERENCES + UNKNOWN` 报告。
- 当前 pipeline 形态的合成诊断报告。
- 合成合法 `PASS` 报告（已执行 MATCH、空原因）和合法 `DRIFT` 报告（已执行 DIFFERENCES、空原因、带 `coverage_gap` P 类原因或带其他 P 类原因）。
- 无 T 类原因场景：合法 `MATCH` + P 原因 + `UNKNOWN`；合法 `MATCH` + `coverage_gap` + `UNKNOWN`；合法 `DIFFERENCES` + 无 T + P 原因 + `DRIFT`。
- `evidence.policy_instance` 未声明形状、`evidence.baseline.record` 与 manifest 内层未知字段仍被接受，验证宽松边界；baseline manifest `null`/对象被接受。

### 非法样本与组合拒绝

- comparison 非法组合：`false+MATCH`、`false+DIFFERENCES`、`true+NOT_PERFORMED`、`MATCH` 带差异、`DIFFERENCES` 空差异、`NOT_PERFORMED` 带覆盖缺口。
- 分类规则非法样本：`DIFFERENCES` + 无 T + `UNKNOWN`（P 类 `control_level`）；`DIFFERENCES` + `coverage_gap` + 无 T + `UNKNOWN`。
- 缺失必填字段：21 个顶层字段逐一删除；嵌套 `baseline.dimensions.freshness`、`observed.scope_hash`、`adapter.version`、`evidence.baseline.record`、`evidence.observed.manifest` 缺失。
- 错误类型/枚举/格式：schema 版本错误、时间类型错误、`discrepancies` 类型错误、`result` 枚举错误、布尔字段类型错误、摘要格式错误、维度状态/独立性等级/策略作者类型/关系枚举/`time_source.trust_boundary` 错误、写路径类型错误、`metadata_shortcut.used` 类型错误等。
- evidence 外层类型：baseline manifest 为数组/数字/字符串被拒绝、record 为数组被拒绝；observed manifest 为数字/数组/字符串/`null` 被拒绝。
- 原因关系错误：UNKNOWN 空原因、UNKNOWN 原因为 `null`、首项不匹配、未知 token、重复 token、类内乱序、基线维度字节序错误、PASS 带原因、DRIFT 空原因但 `result_reason` 非空、DRIFT 首项错误、DRIFT 带 T 类原因、`coverage_gap` token 与记录不一致、V 原因却执行 comparison、NOT_PERFORMED 无 V 原因、`diagnostic_only` 与 T/已执行状态不一致。
- 记录槽位错误：`REMOVED_SINCE_BASELINE` 带 observed 侧、`RESIDUAL` 带 baseline 侧、差异记录使用 `COVERAGE_GAP`、覆盖记录使用非 `COVERAGE_GAP`、覆盖记录两侧皆 `null`、条目为空对象、缺失槽位键、条目路径与记录路径不一致、`t=f` 缺哈希和 `obs`、非法 `obs`、负数大小、`t=l` 缺目标。

## 五、未覆盖或待裁定的字段与语义边界

- `evidence` 完整字段契约仍待规范定义：外层允许额外字段，`evidence.policy_instance` 完全不约束；`evidence.baseline.record` 只要求是对象且不校验内部；`evidence.baseline.manifest` 只约束 `object | null`，`evidence.observed.manifest` 只约束 `object`，两者内部均不校验，不重写 Manifest 或 Baseline Record 校验器。待裁定具体字段集、状态枚举适用范围以及 `policy_instance` 是否应强制为完整 Policy 实例。
- `time_source` 只覆盖规范已定义的 `kind`/`identity`/`resolution`/`deviation`/`trust_boundary`，未增加未定义细节；时间戳 `started_at`/`finished_at` 目前仅要求非空字符串，未收紧到特定时间格式。
- `metadata_shortcut.measured_false_negative` 的规范类型与语义未明确，本轮允许数值、字符串或 `null`；`declared_assumption` 仅允许字符串或 `null`。待裁定是否应限定为比率数值及与 `used` 的组合关系。
- `report_id` 目前仅要求非空字符串，未强制 `vr-` 前缀格式。
- `policy.fields_relied_on` 仅要求非空字符串数组，未逐项限制为 Policy schema 字段名集合；PASS 时是否强制非空也未单独校验（当前只按结构要求数组存在）。
- 未校验可信判定的深层前置条件：不验证 Policy 字段与 `baseline.dimensions`/`independence` 是否互相满足 PASS 条件，不验证 0.1.0 对 `integrity` 状态的限制，不证明基线信任或策略来源；这些属于后续可信 PASS/DRIFT 实现与 conformance runner。未实现完整 conformance。
- 不重新校验差异/覆盖记录所引用 Manifest 条目的完整 Manifest 规则；本轮只覆盖报告层槽位与基本条目结构，未额外校验如“同尺寸 `CONTENT_CHANGED` 两侧必须都有哈希”等 §10.2 深层规则。
- 校验器实现 schema 当前使用的最小 JSON Schema 子集（`$ref`、`type`、`const`、`enum`、`required`、`properties`、`additionalProperties`、`items`、`minItems`/`maxItems`、`uniqueItems`、`minLength`/`maxLength`、`pattern`、`minimum`/`maximum`、`allOf`/`anyOf`/`oneOf`/`not`、`if`/`then`/`else`）。若未来 schema 引入其他关键字，需要扩展实现或引入并固定版本化 `jsonschema` 测试依赖。本轮未增加 `[project.optional-dependencies]`。

## 六、非 editable 安装验证

使用独立临时虚拟环境执行非 editable 安装，不依赖仓库 editable `.venv` 或仓库内 `src` 路径：

```powershell
# 从仓库根目录构建并安装到新虚拟环境
.venv\Scripts\python.exe -m venv C:\Temp\apriv-f7-noneditable-20261215\venv
C:\Temp\apriv-f7-noneditable-20261215\venv\Scripts\python.exe -m pip install --disable-pip-version-check ".[test]"

# 确认导入来源和 schema 路径来自 site-packages，然后从仓库运行 schema 测试
C:\Temp\apriv-f7-noneditable-20261215\venv\Scripts\python.exe -c "import apriv, apriv.report_schema as rs; print('apriv:', apriv.__file__); print('schema:', rs.SCHEMA_PATH); print('keys:', sorted(rs.load_schema())[:3])"
$env:PYTHONDONTWRITEBYTECODE = '1'
C:\Temp\apriv-f7-noneditable-20261215\venv\Scripts\python.exe -m pytest -q -p no:cacheprovider F:\APRIV\apriv\tests\test_report_schema.py
```

实际结果：

- 安装成功：`Successfully installed apriv-0.1.0 ... pytest-9.2.0`。
- `apriv.__file__`：`C:\Temp\apriv-f7-noneditable-20261215\venv\Lib\site-packages\apriv\__init__.py`。
- `SCHEMA_PATH`：`C:\Temp\apriv-f7-noneditable-20261215\venv\Lib\site-packages\apriv\apriv-report-0.1.schema.json`。
- `load_schema()` 正常返回 schema 顶层键，无 `FileNotFoundError`。
- 以该安装运行 `tests/test_report_schema.py`：**92 passed**，0 failed，0 skipped。
- 该验证只覆盖 schema 测试与非 editable 打包读取；全量 Windows 测试另在仓库 `.venv` 运行，见下文。没有声称非 editable 安装环境下完整 Windows pipeline 全量已单独运行。

## 七、测试命令与结果

环境：Windows 11 x64 / NTFS，Python 3.11.9，pytest 9.2.0，仓库 `.venv`。

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_report_schema.py
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
git diff --check
```

结果：

| 运行 | 通过 | 失败 | 错误 | 跳过 | 退出码 |
|---|---:|---:|---:|---:|---:|
| 仓库 `.venv`：`tests/test_report_schema.py` | 92 | 0 | 0 | 0 | 0 |
| 仓库 `.venv`：全量测试 | 309 | 0 | 0 | 1 | 0 |
| 非 editable 临时虚拟环境：`tests/test_report_schema.py` | 92 | 0 | 0 | 0 | 0 |
| `git diff --check` | 通过 | — | — | — | 0 |

唯一跳过仍为 `tests/test_fs_adapter.py` 的真实符号链接创建 `WinError 1314`。既有测试预期未改动，全部继续通过。

## 八、工作树状态与交接事项

以上为 F7 修复轮交付时的历史工作树状态；该轮修改后来提交为 `01d1cd3`。加固轮的工作树状态与 HEAD 见文末“Qwen 审查后的加固”；当前状态基准见 `docs/PROGRESS.md` 顶部。

```text
 M docs/MANIFEST.md
 M docs/PROGRESS.md
 M pyproject.toml
?? docs/reviews/F7_REPORT_SCHEMA_2026-12-15.md
?? src/apriv/apriv-report-0.1.schema.json
?? src/apriv/report_schema.py
?? tests/test_report_schema.py
```

交接：

1. 由产品/规范侧裁定 `evidence` 完整对象契约、`evidence.policy_instance` 字段集与 `metadata_shortcut` 内层语义；裁定后在 schema 中逐步收紧，不改变既有合法 UNKNOWN 报告。
2. 可信 PASS/DRIFT 实现落地时，再增加对策略字段与信任维度/独立性声明一致性的语义校验；本轮 schema 已接受符合 §11 结构的合法 PASS/DRIFT 样本，不代表已实现可信 PASS/DRIFT 或完整 conformance。
3. 如需与外部 `jsonschema` 实现交叉验证，可在测试可选依赖中固定版本并增加兼容性测试；当前仓库环境无该包，校验入口保持零运行时依赖。
4. conformance runner、可信判定实现和 Linux/VM 验证均不在本轮范围，交由后续独立事项。

## 九、Qwen 审查后的加固（2026-12-15）

加固轮起点：`HEAD` 为 `01d1cd3649a9fdbf762ac89608730a9034ef82fa`（`01d1cd3`），工作树干净；Windows 全量基线为 `309 passed, 1 skipped`。外部审查记录的 Linux 实跑 `135 passed / 175 skipped / 0 failed` 只是外部记录，本轮未在本机复跑，也不作为新 Ubuntu CI 结果。

### 实际修改

- `src/apriv/verify.py`：`verify_workspace` 在 `build_report` 后调用 `validate_report(report)`；不合规时抛出 `ReportSchemaError`（`ValueError` 子类），CLI `verify` 按操作错误退出 `1`，stdout 为空，错误写 stderr，失败关闭。
- `src/apriv/cli.py`：新增 `apriv validate-report REPORT`。合法报告退出 `0`，stdout 为 `{"valid":true}`；schema 违规退出 `2`，stdout 为 `{"valid":false,"errors":[...]}`；文件不可读、非 UTF-8 或非法 JSON（含 `NaN` 等非常量）退出 `1`，stdout 为空，错误写 stderr。`validate-report --help` 写明输出字段与退出码；`verify` 成功路径字段/排序/退出码未改。
- `src/apriv/report_schema.py`：建立 `SUPPORTED_SCHEMA_KEYWORDS` 白名单，`validate_schema_document()` 递归扫描 `$defs`、`properties`、`additionalProperties`、`items`、`allOf`/`anyOf`/`oneOf`、`not`/`if`/`then`/`else` 等 schema 节点；遇到 `contains`、`dependentRequired` 等未知关键字抛出 `ReportSchemaError`。`load_schema()` 与 `report_errors()` 均先执行扫描。删除 `SCHEMA_PATH` 与 `Path(__file__)`，只保留 `importlib.resources` 读取机制；本节取代前文关于 `SCHEMA_PATH` 的历史描述。
- `tests/test_report_schema.py`：schema 加载改用 `importlib.resources`；新增未知关键字 fail-closed（`contains`、`dependentRequired` 注入 schema 副本，覆盖加载校验与 `validate_report`/`report_errors`）、`validate-report` CLI 合法/非法/操作错误/帮助契约测试。
- `tests/test_verify.py`：新增 `verify_workspace` 与 CLI `verify` 在 `validate_report` 失败时不返回/不输出报告的 fail-closed 回归。
- `tests/test_cli.py`：帮助列表包含 `validate-report`。
- `.github/workflows/ubuntu-ci.yml`：新增 `ubuntu-latest`、Python 3.11 x64 的 CI，执行 `python -m pip install ".[test]"`、全量 pytest 并保留 JUnit XML；现有 `windows-ci.yml` 未修改。
- `docs/PROGRESS.md`：顶部新增当时的“状态快照（生成时）”（生成时间含时区、完整 HEAD、`git status --porcelain` 摘要），记录生产自校验、CLI、关键字白名单、Ubuntu CI 配置和 Linux 证据边界。该快照后由 2026-12-15 文档同步替换为当前状态基准。
- `docs/MANIFEST.md` §11、`README.md`、`README.zh-CN.md`：同步报告自校验、`validate-report` 输出字段/退出码、Ubuntu CI 当时待运行/待核验及外部 Linux 记录来源；未改变报告字段语义。
- P3：`selected_by: "user"` 本轮不改，登记为已知限制；schema 只校验允许的字符串值，不证明选择者真实性。

### 验证命令与结果

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_report_schema.py
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
git diff --check
```

- 仓库 `.venv`：`tests/test_report_schema.py` **100 passed**；全量 **318 passed, 1 skipped**（唯一跳过仍为真实符号链接创建 `WinError 1314`）。
- 非 editable 安装：新建 `C:\Temp\apriv-f7-hardening-20261215\venv`，执行 `pip install --disable-pip-version-check ".[test]"`、以包内 `importlib.resources` 确认 schema 路径位于 site-packages 的 `apriv\apriv-report-0.1.schema.json`，再运行 `tests/test_report_schema.py` 得 **100 passed**，无 `FileNotFoundError`。
- `git diff --check`：通过。

### 工作树状态与未完成项

加固轮交付时不 commit、不 push。交付时 HEAD 为 `01d1cd3649a9fdbf762ac89608730a9034ef82fa`；交付时工作树清单如下（历史记录）：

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

加固轮交付时仍待完成/核验：Ubuntu CI 当时尚未实际运行（后续 2026-12-15 已取得 Windows CI #7 与 Ubuntu CI #1 的 success 元数据，见下）；外部 Linux 实跑记录未在本机复跑；未实现可信 PASS/DRIFT、自定义 Policy、conformance runner 或 Linux 支持承诺；`evidence` 与 `metadata_shortcut` 等未决边界同前。

后续状态（2026-12-15）：加固轮修改已提交为 `b95d9ab`；该提交的 Windows CI #7 与 Ubuntu CI #1 均 completed / success（公开 API 可见运行、步骤和产物元数据；详细日志返回 HTTP 403，CI 测试计数未在本次更新中复核）。
