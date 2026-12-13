# APRIV 进度备忘（权威状态文件 · 产品主线）

最后更新于 2026-12-14。 [开发原则与 MVP 范围](PRINCIPLES.md)

## 仓库与阶段

- 截至本轮交付，分支为 `main`，`HEAD` 与本地远端跟踪引用 `origin/main` 均为 `37230329f7399ffaf690bdab923ff1f8f34e0986`。暂存区为空。工作树有 18 个已跟踪修改和 7 个未跟踪文件，执行前为 16 个和 6 个。 [Git 状态与文件清单](reviews/DOC_REPAIR_2026-12-14.md)
- 已提交记录包括 `bda5565` 的首个真实诊断闭环、`f713bd6` 的 Windows CI，以及 `3723032` 的文档同步。V Gate 后续实现、相关回归测试和本轮文档修复仍在未提交工作树中。下方的当前实现按工作树记录。
- 产品主线处于 **0.1.0 早期 MVP 实现阶段**。首个普通文件诊断闭环已有针对 `bda5565` 的限定范围独立审查。本轮修复版的独立复评、正式用户验收及阶段推进仍待定。 [首个闭环审查](reviews/FIRST_FIXTURE_REVIEW.md)

## 当前实现

| 环节 | 实现状态 |
|---|---|
| 采集 | `apriv capture` 从本地 NTFS 工作区采集并读回验证 `record.json` 和 `manifest.json`。普通文件在同一个已核验句柄上读取并计算 SHA-256。基线记录的 `trust_status` 为 `not_evaluated` |
| 比较 | `apriv verify` 显式加载基线。基线通过校验时复用其 scope 采集工作区。V 类前置条件通过后，按相对路径配对 |
| 判定 | 使用 `POLICY.md` §1 的完整内置默认实例 `apriv-default`（版本 `0.1.0`）。V 类条件给出 `UNKNOWN / NOT_PERFORMED`。完成比较后，基线信任不足时给出诊断性 `UNKNOWN` |
| 报告 | stdout 的 JSON 保留基线记录、已解析的 Manifest 候选、默认 Policy、有序原因、可用原声明及独立校验的摘要。顶层 scope 优先使用有效观测 scope，不可用时回退到有效基线 scope。报告显式记录未知的独立性信息和存储写权限。完整校验通过的基线保留记录中的完整性保护安排，状态为 `declared_only`。基线摘要没有受保护外部引用 |

首个真实 fixture 在非空目录中把 `payload/state.bin` 从 `alpha\n` 改为同样为 6 字节的 `omega\n`。实测得到 `DIFFERENCES`、一条 `CONTENT_CHANGED`、`result = UNKNOWN` 和 `diagnostic_only = true`。未改写的对照得到 `MATCH + UNKNOWN`。独立审查的结论限于该闭环和实测分支。 [首个 fixture 独立审查](reviews/FIRST_FIXTURE_REVIEW.md)

可记录的普通文件读取失败会保留 `obs` 和枚举大小，在 join 后产生 `COVERAGE_GAP`。V gate 报告的 `comparison.performed=false`，差异与覆盖缺口数组为空，`diagnostic_only=false`。已保存基线不可读取、采集未产出 Manifest 或 join 运行失败时，CLI 退出 `1`，stdout 为空，错误写入 stderr。生成 `UNKNOWN` 报告时退出 `2`。 [CLI 快速开始](../README.zh-CN.md#快速开始) · V gate 实施报告原文见项目外部档案 `stage1\reviews\V_GATE_UNKNOWN_REPORT_FIX.md`

## V Gate 实现与验收

Kimi 对首轮 V Gate 工作树的独立审查结论为 **PASS WITH LIMITATIONS**。其复验确认 V 门核心行为与原因排序，并要求在主张完整符合 §10.1 和 §11 前先处理 F1、F3、F4。后续修复的实现和 Agent 自测见表，逐项独立复评与正式用户验收待进行。该审查 §7–§8 原文见项目外部档案 `stage1\reviews\KIMI_V_GATE_UNKNOWN_INDEPENDENT_REVIEW.md`。

| 发现 | 工作树实现 | Agent 自测 | 独立审查 | 正式验收 |
|---|---|---|---|---|
| F1 复合 V 原因 | 已修复，独立收集可判定原因 | 碰撞、无效 scope、算法的复合向量回归通过 | 首轮部分确认缺陷，修复版待复评 | 待用户验收 |
| F2 原因排序 | 原有 §11.2 顺序保留 | 定向回归断言完整顺序 | 首轮确认符合 §11.2，后续变更在上述复评范围内 | 待用户验收 |
| F3 scope 回退 | 已修复，观测 scope 不可用时保留有效基线 scope | schema/domain 不受支持的字段回归通过 | 首轮确认缺陷，修复版待复评 | 待用户验收 |
| F4 报告引用语义 | 已修复，区分摘要可用性、原声明和校验状态 | 损坏记录、scope、根哈希及未采集等分支回归通过 | 首轮部分确认缺陷，修复版待复评 | 待用户验收 |
| F5 独立性字段 | 已修复，补齐声明并记录未知项 | 诊断比较、V 报告和直接调用回归通过 | 首轮部分确认缺陷，修复版待复评 | 待用户验收 |
| F6 完整性安排来源 | 已修复，保留通过本地校验的记录声明 | 两种保护声明、V 门及无效记录分支回归通过 | 首轮确认缺陷，修复版待复评 | 待用户验收 |

各轮 V Gate 修复与自测原文见项目外部档案 `stage1\reviews\`：`V_GATE_UNKNOWN_REPORT_FIX.md`（首轮）、`V_GATE_UNKNOWN_F1_F3_F4_FIX.md`、`V_GATE_UNKNOWN_F5_F6_FIX.md`。

## 验证记录

| 验证 | 结果 |
|---|---|
| 首个 fixture 独立审查，`bda5565` | 定向 10 项通过。全量 151 PASS、0 FAIL、1 SKIP。独立 CLI 子进程复验确认哈希和原因顺序 |
| 文档同步本机复跑，`f713bd6` | Windows/NTFS、Python 3.11.9 x64、pytest 9.2.0。`python -m pytest -q`，151 PASS、0 FAIL、1 SKIP。当前账号创建符号链接返回 `WinError 1314` |
| 中英文 README 快速开始 | 两份 PowerShell 示例一致。在干净源码副本和新建虚拟环境中执行，基线保存成功，`verify` 退出 `2` 并保存 `DIFFERENCES + UNKNOWN` JSON 报告 |
| V 类报告修复，本机 | Windows/NTFS、Python 3.11.9 x64、pytest 9.2.0。定向 56 项通过。全量收集 179 项，178 PASS、0 FAIL、1 SKIP，跳过原因为 `WinError 1314`。独立 CLI 复核了 `ambiguous`、`invalid_manifest` 与操作失败出口 |
| V Gate F1 / F3 / F4 回归，本机 | V Gate 定向选中 48 项，48 PASS、0 FAIL、0 SKIP。全量收集 196 项，195 PASS、0 FAIL、1 SKIP，跳过原因为 `WinError 1314`。字段用例、命令和计数见外部档案同名记录。 |
| V Gate F5 / F6 回归，本机 | 定向选中 28 项，28 PASS、0 FAIL、0 SKIP。全量收集 202 项，201 PASS、0 FAIL、1 SKIP，跳过原因为 `WinError 1314`。字段决策与验证记录见外部档案同名记录。 |
| 文档完整性独立审查，2026-12-13 | 审查者在后续修复工作树复跑全量，收集 202 项，201 PASS、0 FAIL、1 SKIP，并复现 README 快速开始。产品逐项独立复评和正式验收仍待进行。复现证据原文见外部档案 `stage1\reviews\DOC_COMPLETENESS_REVIEW_2026-12-13.md` 第 8 节。 |
| GitHub Actions `Windows CI #1`，`f713bd6` | 2026-12-13 的 `main` push 触发运行。GitHub 显示测试步与 JUnit 上传步成功，`apriv-pytest-windows` 已列出。云端用例计数、SKIP 原因和实际包版本待通过登录查看日志或 XML 核验 |

[GitHub Actions 运行记录](https://github.com/fulingfufu/apriv/actions/runs/49111621514) · [CI 实施与本地日志](reviews/CI_IMPLEMENTATION_REPORT.md)

## 已知限制与待核验事项

- 可信 `PASS` 和 `DRIFT`、自定义 Policy 加载与校验、通用比较和分类验收矩阵待实现或验证。CLI 的成功采集只确认基线已保存并读回。报告中的控制、隔离和工作区静止性仍未建立。
- **F7** 正式的机器可验证报告 schema 和全量字段验证尚未实现。已有报告测试断言部分字段及用例，`MANIFEST.md` §11 以示例和条文描述报告。
- **F8** `scope_mismatch` 和 `root_mismatch` 只有双 Manifest 向量的证据。普通 CLI 复用基线 scope，当前没有 scope 覆盖的 CLI 接口。0.1.0 允许这一接口边界。 [MANIFEST §4.1](MANIFEST.md#41-scope-fields)
- 末文件删除导致空观测时，`expect_empty_root=false` 的现有 scope 会使采集失败。可保留的重解析点打开失败以 `t=o` 加 `obs` 记录，打开后目标读取或校验失败仍可终止采集。真实符号链接闭环的本机验证受权限限制。ADS 内容与硬链接身份按类别披露为域外，采集器没有逐对象探测。 [MANIFEST §1.3](MANIFEST.md#13-symlink-policy)
- 采集通过前后元数据检查检测部分并发变化。工作区快照一致性和基线存储写边界仍待验证。已有 `empty-tree` 和 `empty-file` 两份哈希向量，其余 fixture 的期望根哈希和完整 conformance runner 待补。 [MANIFEST §12](MANIFEST.md#12-conformance-vectors)

### 待复核的独立审查发现（P3）

- **`selected_by` 硬编码。** `report.py` 把 `selected_by` 固定写为 `"user"`（`src/apriv/report.py:145`）。当前唯一受支持的 CLI 选择路径确实由用户选择，不构成事实失真；但该实现无法表达未来由 Host 选择基线的情形。
- **测试吞掉非权限错误。** `tests/test_fs_adapter.py:338` 用 `except (OSError, NotImplementedError)` 统一 `pytest.skip`，符号链接创建失败的非权限原因也会变成 SKIP，损失失败信号。

两项均为独立审查 `KIMI_INDEPENDENT_AUDIT_2026-12-13.md` 判定的 P3、部分确认，尚未处置。审查原文存于项目外部档案 `stage1\reviews\`。

### 未决规范问题

1. **C/I 的 `meets` 运算。** 现行规范不为 C/I 定义全序，C3 不证明 C2。门槛满足关系仍待定义，当前 CLI 的两轴均为 `UNKNOWN`。 [SPEC §6.6](SPEC.md#66-independence-has-two-axes) · [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
2. **结构化时间源声明的失败原因。** MANIFEST §10.4 第 11 项缺少结构声明失败的对应 token。当前 Manifest 字段结构由候选校验检查，通用报告出口仍待裁定。 [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
3. **`time_source_outside_boundary_required: false` 的含义。** 边界内时间源是否及如何支持 freshness、quiescence 仍待裁定。内置默认实例使用 `true`。 [POLICY §2](POLICY.md#2-fields) · [MANIFEST §10.4](MANIFEST.md#104-pass-preconditions)
4. **存在但无法解析的 `record.json`。** 当前实现按操作错误退出，规范需明确该类输入的出口。 [基线读取实现](../src/apriv/baseline.py) · [SPEC §9](SPEC.md#9-verification-model)
5. **`evidence` 的规范地位。** MANIFEST §11.6 描述了候选证据，但完整对象及 `evidence.policy_instance` 的字段契约待定义。 [MANIFEST §11.6](MANIFEST.md#116-scope-and-candidate-references)
6. **关联的产品设计。** 上述问题引出的跨域原因映射和报告完整校验仍需产品决策，按独立事项评估。来源见外部档案 `stage1\reviews\DOC_COMPLETENESS_REVIEW_2026-12-13.md` 第 7 节。

## 文档入口

- 历史审查、实验原始证据与决策记录存于项目外部档案 `F:\APRIV-archive`（入口为其中的 `INDEX.md`），不是仓库内容。
- 中英文 README 提供相同的 PowerShell 示例、输入输出路径、退出码和 CI 入口。 [中文](../README.zh-CN.md) · [English](../README.md)
- 规范文档的实现状态栏指向本页。阶段 1 审查及六阶段流程的原文存于项目外部档案：`stage1\handoffs\SESSION_HANDOFF_2026-12-11.md`、`stage1\reviews\kimi-stage1-final.md`。
- 2026-12-14 的文档一致性修复及对照检查待用户审阅。 [本轮工作记录](reviews/DOC_REPAIR_2026-12-14.md)
- Windows 平台研究记录由独立研究线维护。 [研究进度](../research/windows/PROGRESS.md)
