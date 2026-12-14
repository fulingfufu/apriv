# APRIV 证据与平台测试收口记录

2026-12-15（Asia/Shanghai）。本记录覆盖历史证据等级、跨平台测试声明、测试跳过粒度和权威进度 Git 状态。工作树保持未提交，不执行 commit 和 push。

2026-12-15 注：本记录所述工作树修改后来提交为 `03b743c`；文中的“未提交”指该轮交付时的工作树状态。

## 起点与材料核验

- 仓库为 `F:\APRIV\apriv`，分支为 `main`，开工时 `HEAD` 与 `origin/main` 同为 `65735233588b66f9c4f1ea87ae5d6a6b1824f7fe`，短哈希为 `6573523`。
- 开工时 `git status --short --untracked-files=all` 和 `git diff --stat` 均无输出。
- 上一轮已经提交为 `6573523`，本轮没有回退已有提交。
- 上一轮历史复跑脚本实际位于 `C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py`。相关快照目录为 `C:\Temp\apriv-vgate-start-ab497f1ecf6c4f0ba7db133f5b9509a4`、`C:\Temp\apriv-f5-f6-start-39daca4706234aed9811bfb156ea0ad8` 和 `C:\Temp\apriv-doc-repair-start-f7e9d1f1c6174fed9e23be15f0ddb572`。
- 上述脚本和快照不在仓库，也不在 `F:\APRIV-archive`。`F:\APRIV-archive` 在本轮只读，没有移动、删除或修改任何文件。

## 一、三项实际修改

### 历史证据等级与审查角色

- `docs/PROGRESS.md` 新增三档证据等级定义，并为验证记录逐条增加等级和依据。
- `docs/PROGRESS.md` 的 V Gate 表把 Kimi 等角色写为“模型/Agent 审查（独立于实现者）”。工作树实现标为当前可复算，历史 Agent 自测和模型/Agent 审查标为历史存档，正式验收继续保留待验收状态。
- `docs/reviews/TARGETED_FIX_2026-12-14.md` 保留原“原记录的证据级别”列，新增“证据等级”与“复算依赖”两列。原记录中的 145 / 1、151 / 1 等审查计数及 Kimi 初审、文档审查实跑方式原样保留；上一轮复跑计数和结论未改写。
- 两份 README 同步审查角色和证据口径，说明 2026-12-14 复跑依赖仓库外的临时脚本与快照。README 的快速开始命令仍属于当前可复算命令。

### 测试跳过粒度

- 新增 `tests/test_fs_adapter_portable.py`，承载 `test_case_collision_detection_is_not_filesystem_dependent`、`test_enumeration_layout_offsets_are_pinned` 和 `test_symlink_target_decoder_matches_readlink_semantics`。
- 从 `tests/test_fs_adapter.py` 移出上述三个纯逻辑用例及其合成缓冲区辅助函数。
- `tests/test_fs_adapter.py` 继续对真实 Windows NTFS 适配器测试使用模块级 skip。真实句柄、目录枚举、NTFS 检查、junction、锁和权限行为没有改变测试粒度。
- `docs/PROGRESS.md`、`README.md` 和 `README.zh-CN.md` 改为说明非 Windows 实跑尚未验证。没有把未执行的平台写成已支持。

### 权威进度和历史记录

- `docs/PROGRESS.md` 更新为 2026-12-15，并记录 `6573523` 已提交且当前工作树干净。
- `docs/PROGRESS.md` 增加本轮拆分后的当前可复算测试结果。
- `docs/reviews/TARGETED_FIX_2026-12-14.md` 增加后来提交为 `6573523` 的日期注记，原始计数和结论保持不变。
- 本轮没有修改 `research/windows/PROGRESS.md`，没有修改 `report.py`、`classify.py`、`compare.py` 或规范文件。

## 二、历史证据等级对照

证据等级按仓库当前能否重跑来定义。当前可复算表示仓库内命令和材料足以重跑。历史存档表示原始记录或副本可取得，当前仓库无法独立复算对应的历史运行。不可核验声明表示当前只有文字或元数据，原始日志或产物不可取得。

| 验证声明 | 等级 | 依据 |
|---|---|---|
| 2026-12-15 拆分后的 Windows 测试 | 当前可复算 | 当前仓库包含测试模块和运行命令，结果为可移植模块 3 通过，定向 77 通过 / 1 跳过，相关模块 198 通过 / 1 跳过，全量 217 通过 / 1 跳过 |
| README 快速开始 | 当前可复算 | PowerShell 输入构造、`capture` 和 `verify` 命令在两份 README 内，所需环境为 Windows 和 NTFS |
| `bda5565` 首个 fixture 的模型/Agent 审查（独立于实现者） | 历史存档 | 原始审查副本在 `docs/reviews/FIRST_FIXTURE_REVIEW.md`，精确历史复算使用历史脚本和材料 |
| `f713bd6` 文档同步本机复跑 | 历史存档 | 原始记录保留计数，复算依赖 `C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py` 和外部重建目录 |
| 首轮 V Gate 自测及 Kimi 的模型/Agent 审查（独立于实现者） | 历史存档 | 复算依赖 `replay.py` 和 `C:\Temp\apriv-vgate-start-ab497f1ecf6c4f0ba7db133f5b9509a4` 快照 |
| F1 / F3 / F4 历史实现自测 | 历史存档 | 复算依赖 `replay.py` 和 `C:\Temp\apriv-f5-f6-start-39daca4706234aed9811bfb156ea0ad8` 快照 |
| F5 / F6 历史实现自测及文档模型/Agent 审查 | 历史存档 | 复算依赖 `replay.py` 和 `C:\Temp\apriv-doc-repair-start-f7e9d1f1c6174fed9e23be15f0ddb572` 快照 |
| 2026-12-13 文档完整性模型/Agent 审查（独立于实现者） | 历史存档 | 原文在 `F:\APRIV-archive\stage1\reviews\DOC_COMPLETENESS_REVIEW_2026-12-13.md`，当前仓库没有该次原始运行材料 |
| GitHub Actions `Windows CI #1` | 不可核验声明 | 云端日志接口返回 HTTP 403，JUnit 下载接口返回 HTTP 401。公开 API 元数据不能提供云端用例计数、跳过原因和实际版本 |
| 2026-12-14 定向修复 Agent 自测 | 历史存档 | 原始计数在历史记录，精确复算使用仓库外的临时脚本、快照和日志。原始计数未改写 |

历史复算的最小调用方式已写入 `docs/reviews/TARGETED_FIX_2026-12-14.md`。

```powershell
& .\.venv\Scripts\python.exe C:\Temp\apriv-targeted-20261214-fc1fecf1\replay.py
```

该命令依赖列出的外部临时材料，当前仓库单独不能重建这些历史运行。

## 三、平台依赖和测试标记

| 测试位置 | 当前粒度 | 平台依据 |
|---|---|---|
| `tests/test_fs_adapter.py` | 模块级 Windows skip | 大多数用例调用 Windows 句柄、NTFS 卷检查、句柄目录枚举、真实 junction、独占锁、重解析点或权限行为 |
| `tests/test_fs_adapter_portable.py` | 不跳过 | 三个用例只调用 `fs_adapter` 中的纯逻辑、`ctypes.Structure` 布局检查和合成重解析缓冲区解析，不创建 Windows 对象 |
| `tests/test_baseline.py` | 模块级 Windows skip | 测试通过真实采集构造基线并验证 Windows 适配器边界 |
| `tests/test_verify.py` | 模块级 Windows skip | `baseline_workspace` 进行真实 Windows 采集，所有验证路径依赖该基线 |
| `tests/test_cli.py` | 逐用例 Windows skip | 帮助和参数错误用例可移植，capture 成功和采集失败用例使用 Windows 适配器 |

没有进行整体测试重排。拆分只把三个可移植用例从适配器模块移到独立模块，真实 Windows 行为仍由原模块覆盖。

## 四、定向与全量测试

环境为 Windows 11 x64 build 26200，`F:` 工作区和 `C:\Temp` 测试目录为 NTFS，PowerShell 7.7.0，Git 2.54.0.windows.1，Python 3.11.9，pytest 9.2.0。

本轮使用 `-p no:cacheprovider`，JUnit 文件保存在 `C:\Temp\apriv-evidence-platform-20261215`。定向选择加入了三个新模块用例及已有 collision 回归，因此与上一轮定向表达式相比多选 4 项。全量和相关模块的收集总数没有变化。

| 运行 | 通过 | 失败 | 错误 | 跳过 | 未选 | 退出 |
|---|---:|---:|---:|---:|---:|---:|
| 可移植模块 `tests/test_fs_adapter_portable.py` | 3 | 0 | 0 | 0 | 0 | 0 |
| 定向回归 | 77 | 0 | 0 | 1 | 98 | 0 |
| 相关模块 | 198 | 0 | 0 | 1 | 0 | 0 |
| 全量 | 217 | 0 | 0 | 1 | 0 | 0 |

唯一跳过为 `tests/test_fs_adapter.py:322` 的真实符号链接创建。当前账号创建符号链接返回 `WinError 1314`，测试按既有边界执行 skip。没有失败和错误。

拆分后全量仍为 217 通过、1 跳过。原模块减少三个测试，新模块增加三个测试，完整收集数保持不变。相关模块仍为 198 通过、1 跳过。

## 五、文档同步情况

- `docs/PROGRESS.md` 已同步证据等级、模型/Agent 审查角色、历史材料路径、当前 Git 状态、非 Windows 未验证状态和本轮测试结果。
- `README.md` 与 `README.zh-CN.md` 已同步证据等级说明、历史复算依赖、模型/Agent 审查角色、可移植模块位置和非 Windows 未验证声明。
- `docs/reviews/TARGETED_FIX_2026-12-14.md` 已同步历史复算脚本位置、三个快照目录、证据等级、CI 不可核验状态、平台拆分和提交日期注记。上一轮原始计数与结论保持不变。
- `research/windows/PROGRESS.md` 未修改。
- `git diff --check` 通过。

## 六、非 Windows 实跑证据

本轮没有进行非 Windows 平台实跑验证，因此没有可用的非 Windows 测试结果。本轮没有声称非 Windows 已支持，README 和进度页均写为“尚未验证”。

## 七、尚存风险与用户裁定事项

- 历史测试数字仍依赖仓库外的临时脚本、快照、日志或外部档案。它们已按历史存档分级，不能作为当前仓库独立复算结果。
- GitHub Actions `Windows CI #1` 仍只有公开 API 元数据，详细日志和 JUnit 不可取得，保留不可核验声明。
- 真实符号链接闭环仍受当前账号缺少 `SeCreateSymbolicLinkPrivilege` 影响。其他 Windows 错误不会被转成 skip。
- 非 Windows 平台本轮没有测试；可移植模块的实际跨平台运行结果仍未验证。
- 本轮没有新增 per-invariant schema 字段。当前 `comparison.performed=false` 与 `comparison.outcome=NOT_PERFORMED` 已提供报告级机器可读状态，因此本轮采用 A 方案，保持现有表达。若后续需要逐检查状态，最小裁定是 B 方案，在未来兼容的报告扩展中增加可选状态字段，再单独评估 schema 和消费者迁移。

## 八、工作树状态

本轮不 commit、不 push。交付时工作树保持未提交，新增和修改文件如下。

```text
 M README.md
 M README.zh-CN.md
 M docs/PROGRESS.md
 M docs/reviews/TARGETED_FIX_2026-12-14.md
 M tests/test_fs_adapter.py
?? docs/reviews/EVIDENCE_PLATFORM_FIX_2026-12-15.md
?? tests/test_fs_adapter_portable.py
```

当前 `HEAD` 仍为 `6573523`，没有暂存文件。
