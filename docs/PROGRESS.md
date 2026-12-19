# APRIV 进度备忘（权威状态文件 · 产品主线）

## 当前状态

产品主线处于 **0.1.0 早期 MVP 实现阶段**：内置默认 Policy 下 `capture → compare → classify → report` 闭环可运行并输出诊断性 `UNKNOWN`；独立审查复评与正式验收待进行。 [开发原则与 MVP 范围](PRINCIPLES.md)

2026-12-19 本地全量测试：`Set-Location F:\APRIV\apriv; $env:PYTHONDONTWRITEBYTECODE='1'; .\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` → `465 passed, 1 skipped in 14.47s`（唯一跳过为真实符号链接创建 `WinError 1314`）。

## 已实现

- Windows/NTFS 工作区基线采集（`apriv capture`），在同一已核验句柄上读取并哈希文件内容，读回校验 `record.json` 与 `manifest.json`。
- Manifest 构建与校验、规范化 JSON（`apriv-canon/0.1`）、SHA-256、状态投影 root hash、钉住目录句柄枚举与 128 位文件身份绑定、忽略子树计数。
- `apriv verify` 加载基线、复用基线 scope 采集、V 类前置条件门（阻断时 `UNKNOWN / NOT_PERFORMED`）与按相对路径配对；join 后产出诊断性 `MATCH` / `DIFFERENCES` 与 `COVERAGE_GAP`。
- 内置 `apriv-default`（`0.1.0`）Policy、结构化 JSON 报告（scope 回退、V → T → P 原因排序、`limitations` 与独立性字段）。
- `apriv-report/0.1` 机器可读 schema（随包分发）、生产路径自校验（失败按操作错误）及 `apriv validate-report` CLI。
- 自定义 Policy 文件加载与 POLICY §3 校验（`apriv verify --policy FILE`），按 MANIFEST §10.3.4 第 4–6 步分类；显式宽松 Policy 可产出 `DRIFT`（退出码 3），报告在 `policy.limitations` 逐项列出放宽。
- 支持 `apriv-policy/0.2` 的 `require_substantiated_independence` 与 `examples/policies/local-pass.json`：显式 Policy 放弃独立性 substantiation 时，未改动且无覆盖缺口的工作区可产出 `PASS`（退出码 0），报告仍记录两条轴并就放弃项在 `policy.limitations` 披露；0.1 与默认 `apriv-default` 行为不变。
- 2026-12-19 安全/校验加固（P2-01）：采集器不再静默丢弃根/普通子目录/非剪枝 ignored 父目录的已检测目录不稳定；根不稳定失败关闭，普通与非剪枝 ignored 父目录保留 `unstable` 采集级 `CollectionIssue`，剪枝 ignored 子树仍仅计数、不做稳定性保证。
- 2026-12-19 安全/校验加固（P2-02）：基线 store 根及祖先按句柄固定并校验 128-bit FileId、拒绝重解析点，并以对象身份确认 store 不在工作区；baseline 目录/manifest/record 的写入与读回绑定同一已验证对象，失败清理未发布目录与临时文件。
- 2026-12-19 安全/校验加固（P2-03）：baseline 加载/绑定重算并比对 `ignore_digest`，并校验 manifest 可推导的 `obs`/`t=o` 条目在 `record.coverage_gaps` 中存在对应缺口；非 manifest 路径的额外采集 issue、`ignored_path_count`、`limitations` 仍按采集声明保留。
- 2026-12-19 报告语义校验（A2）：`validate-report`/`report_errors` 按报告对顶层引用字段的声称进行内嵌语义校验：`baseline.record_digest` 非 null 时校验内嵌 record 与摘要/`baseline_id`/`task_id`；`baseline.manifest_id`/`manifest_digest` 非 null 时校验内嵌 manifest 与顶层哈希引用；`baseline.validated=true` 时另校验 record+manifest 绑定及全部顶层字段一致性；`comparison.performed=true` 或 `observed.manifest_id`/`manifest_digest` 非 null 时要求并严格校验内嵌 observed manifest 与顶层引用；仅 `observed.root_hash`/`scope_hash` 非 null 时只要求 `evidence.observed` 存在，不强制 manifest 合法（符合 §11.6）；不再依赖 `evidence.observed.status`。未作任何声称的既有 V-gate 报告继续保留故意不合法或为 null 的候选证据。`--store` 现须为工作区外的绝对本地盘路径（相对路径、UNC/远程、重解析点路径会被拒绝）。

## 未实现 / 已知限制

- 可信 `PASS` 与通用分类验收矩阵未实现；当前 `PASS` 需显式 Policy（如 `local-pass.json`）放弃独立性 substantiation 及其他必要信任要求，控制与隔离两轴仍记为 `UNKNOWN`，默认 `apriv-default` 仍只产出 `UNKNOWN`。 [POLICY §4](POLICY.md#4-default-policy) · [MANIFEST §8.1](MANIFEST.md#81-evidence-required-to-claim-a-protected-arrangement) · [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
- 报告 schema 的结构契约仍不约束内嵌对象内部字段；语义校验按顶层引用字段的声称覆盖内嵌 Baseline Record/Manifest 与 observed manifest（未作声称的 V-gate 候选证据按 §11.6 保留）。完整 `evidence` 与 `evidence.policy_instance` 字段契约及 `metadata_shortcut` 内层类型仍待规范裁定，未实现完整 conformance。 [MANIFEST §11](MANIFEST.md#11-report-schema) · [MANIFEST §11.6](MANIFEST.md#116-scope-and-candidate-references)
- `scope_mismatch` 与 `root_mismatch` 只有双 Manifest 向量证据；普通 CLI 复用基线 scope，当前没有 scope 覆盖的 CLI 接口（0.1.0 允许该边界）。 [MANIFEST §4.1](MANIFEST.md#41-scope-fields)
- 末文件删除导致空观测时，`expect_empty_root=false` 的现有 scope 会使采集失败；可保留的重解析点打开失败以 `t=o` 加 `obs` 记录，打开后目标读取或校验失败仍终止采集；真实符号链接闭环本机验证受权限限制。 [MANIFEST §1.3](MANIFEST.md#13-symlink-policy) · [MANIFEST §2.4](MANIFEST.md#24-root-preconditions)
- ADS 内容与硬链接身份按类别披露为域外，采集器没有逐对象探测；权限域（DACL/Owner）等域外项不实现。 [MANIFEST §1.2](MANIFEST.md#12-not-captured) · [SPEC §15](SPEC.md#15-features-not-included-in-version-010)
- 采集通过前后元数据检查检测部分并发变化；工作区快照一致性仍待验证。基线 store 已做对象级句柄固定与 FileId 校验，但检查后替换的真实并发竞态、不同 ACL/权限组合与实际 Windows 替换时序仍待客观验证；已有 `empty-tree` 与 `empty-file` 两份哈希向量，其余期望根哈希和完整 conformance runner 待补。 [MANIFEST §12](MANIFEST.md#12-conformance-vectors) · [SPEC §12.2](SPEC.md#122-concurrent-state-changes)
- `selected_by` 固定为 `"user"`；schema 只能校验枚举，不能证明选择者真实性，尚无 Host 选择路径。 [MANIFEST §11.6](MANIFEST.md#116-scope-and-candidate-references)
- USN/VSS 采集、签名锚点与密钥管理、外部锚定、数据库/多 Agent 协作按范围不存在（不是当前待办）。 [SPEC §15](SPEC.md#15-features-not-included-in-version-010) · [MANIFEST §14](MANIFEST.md#14-out-of-scope)

## 未决规范问题

1. **C/I 的 `meets` 运算。** 现行规范不为 C/I 定义全序，C3 不证明 C2，门槛满足关系仍待定义；当前 CLI 的两轴均为 `UNKNOWN`。 [SPEC §6.6](SPEC.md#66-independence-has-two-axes) · [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
2. **结构化时间源声明的失败原因。** MANIFEST §10.4 第 11 项缺少结构声明失败的对应 token，通用报告出口仍待裁定。 [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
3. **`time_source_outside_boundary_required: false` 的含义。** 边界内时间源是否及如何支持 freshness、quiescence 仍待裁定；内置默认实例使用 `true`。 [POLICY §2](POLICY.md#2-fields) · [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
4. **存在但无法解析的 `record.json`。** 当前实现按操作错误退出，规范需明确该类输入的出口。 [SPEC §9](SPEC.md#9-verification-model) · [基线读取实现](../src/apriv/baseline.py)
5. **`evidence` 的规范地位。** MANIFEST §11.6 描述了候选证据，但完整对象及 `evidence.policy_instance` 的字段契约待定义。 [MANIFEST §11.6](MANIFEST.md#116-scope-and-candidate-references)
6. **关联的产品设计。** 上述问题引出的跨域原因映射和报告完整校验仍需产品决策，按独立事项评估（来源见外部档案 `stage1\reviews\DOC_COMPLETENESS_REVIEW_2026-12-13.md` 第 7 节）。

## 下一步

- 推进可信 `PASS` 所需的可复核基线保护、独立性/静止性证据与相关规范裁定；显式示例见 `examples/policies/local-pass.json`（放弃独立性 substantiation）与 `examples/policies/local-drift.json`。
- 交接待办见 `F:\APRIV\APRIV_TODO_2026-12-15.md`。

历史进度、V Gate 审查表与验证记录见外部档案：`F:\APRIV-archive\progress-history-2026-12-15.md`
