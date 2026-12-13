# APRIV 进度备忘（权威状态文件 · 产品主线）

最后更新于 2026-12-13。文档同步开始时 `main` 与 `origin/main` 均指向 `f713bd6a96f56a00555d36727bf69f8c5e5f4082`。项目处于 0.1.0 早期实现阶段。 [开发原则与 MVP 范围](PRINCIPLES.md)

## 当前实现

| 环节 | 实现状态 |
|---|---|
| 采集 | `apriv capture` 从本地 NTFS 工作区采集并读回验证 `record.json` 和 `manifest.json`。普通文件在同一个已核验句柄上读取并计算 SHA-256。基线记录的 `trust_status` 为 `not_evaluated` |
| 比较 | `apriv verify` 显式加载基线，以相同 scope 重新采集工作区，按相对路径配对。报告分别记录差异和覆盖缺口 |
| 判定 | 使用 `POLICY.md` §1 的完整内置默认实例 `apriv-default`（版本 `0.1.0`）。基线信任门槛不足时，完成比较会给出诊断性 `UNKNOWN` 和有序的 `result_reasons` |
| 报告 | stdout 的 JSON 包含基线记录、两侧 Manifest、完整默认 Policy 和摘要，可复核比较。基线摘要没有受保护外部引用 |

首个真实 fixture 在非空目录中把 `payload/state.bin` 从 `alpha\n` 改为同样为 6 字节的 `omega\n`。实测得到 `DIFFERENCES`、一条 `CONTENT_CHANGED`、`result = UNKNOWN` 和 `diagnostic_only = true`。未改写的对照得到 `MATCH + UNKNOWN`。独立审查的结论限于该闭环和实测分支。 [首个 fixture 独立审查](reviews/FIRST_FIXTURE_REVIEW.md)

可记录的普通文件读取失败会保留 `obs` 和枚举大小，并在报告中产生 `COVERAGE_GAP`。同尺寸文件缺一侧哈希时，无法确认内容变化。无法形成合法 Manifest、检测到根不稳定或无法完成 join 时，CLI 退出 `1`，stderr 给出错误。完成诊断报告时 CLI 退出 `2`。 [CLI 快速开始](../README.zh-CN.md#快速开始)

## 验证记录

| 验证 | 结果 |
|---|---|
| 首个 fixture 独立审查，`bda5565` | 定向 10 项通过。全量 151 PASS、0 FAIL、1 SKIP。独立 CLI 子进程复验确认哈希和原因顺序 |
| 文档同步本机复跑，`f713bd6` | Windows/NTFS、Python 3.11.9 x64、pytest 9.2.0。`python -m pytest -q`，151 PASS、0 FAIL、1 SKIP。当前账号创建符号链接返回 `WinError 1314` |
| 中英文 README 快速开始 | 两份 PowerShell 示例一致。在干净源码副本和新建虚拟环境中执行，基线保存成功，`verify` 退出 `2` 并保存 `DIFFERENCES + UNKNOWN` JSON 报告 |
| GitHub Actions `Windows CI #1`，`f713bd6` | 2026-12-13 的 `main` push 触发运行。GitHub 显示测试步与 JUnit 上传步成功，`apriv-pytest-windows` 已列出。云端用例计数、SKIP 原因和实际包版本待通过登录查看日志或 XML 核验 |

[GitHub Actions 运行记录](https://github.com/fulingfufu/apriv/actions/runs/49111621514) · [CI 实施与本地日志](reviews/CI_IMPLEMENTATION_REPORT.md)

## 已知限制与待核验事项

- 可信 `PASS` 和 `DRIFT`、自定义 Policy 加载与校验、通用比较和分类验收矩阵待实现或验证。CLI 的成功采集只确认基线已保存并读回。报告中的控制、隔离和工作区静止性仍未建立。
- 可读但非法的基线当前走操作错误出口。`SPEC.md` §9 和 `MANIFEST.md` §10.3.4 的 V 类 `UNKNOWN` 报告仍待实现。`SPEC.md` §6.10 与 `POLICY.md` §3 关于缺失 Policy 字段的条文冲突仍待裁定。
- 末文件删除导致空观测时，`expect_empty_root=false` 的现有 scope 会使采集失败。符号链接目标读取失败的表示也仍有限制。ADS 内容与硬链接身份按类别披露为域外，采集器没有逐对象探测。
- 采集通过前后元数据检查检测部分并发变化。工作区快照一致性、基线存储写边界和完整 0.1 一致性测试仍待验证。仓库的 `conformance/expected-hashes.json` 记录两份哈希向量，`MANIFEST.md` §12 的整组场景属于验收目标。

## 文档入口

- 中英文 README 提供相同的 PowerShell 示例、输入输出路径、退出码和 CI 入口。 [中文](../README.zh-CN.md) · [English](../README.md)
- 规范文档的实现状态栏指向本页。阶段 1 审查及六阶段流程保留在历史交接和 Kimi 审查原文中。 [历史交接](SESSION_HANDOFF_2026-12-11.md) · [Kimi 审查](reviews/kimi-stage1-final.md)
- Windows 平台研究记录由独立研究线维护。 [研究进度](../research/windows/PROGRESS.md)
