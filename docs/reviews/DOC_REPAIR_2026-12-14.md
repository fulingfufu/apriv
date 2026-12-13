# APRIV 文档一致性修复记录

2026-12-14（Asia/Shanghai）。执行者 Astra 6.3。独立文档审查原文见项目外部档案 `stage1\reviews\DOC_COMPLETENESS_REVIEW_2026-12-13.md`。

## 起始 Git 状态

- 仓库为 `F:\APRIV\apriv`，分支 `main`。`HEAD` 和本地远端跟踪引用 `origin/main` 均为 `37230329f7399ffaf690bdab923ff1f8f34e0986`，与审查基线一致。`git diff --cached --name-status` 无输出。
- 已有 16 个已跟踪改动，均未暂存。文件为 `README.md`、`README.zh-CN.md`、`docs/{MANIFEST,PRINCIPLES,PROGRESS,SPEC,SPEC.zh-CN}.md`、`research/windows/PROGRESS.md`、`src/apriv/{baseline,classify,cli,compare,manifest,report,verify}.py`、`tests/test_verify.py`。起始 `git diff --stat` 合计 16 files changed, 1158 insertions(+), 413 deletions(-)。
- 已有 6 个未跟踪文件，均在 `docs/reviews/`。分别为 `DOC_COMPLETENESS_REVIEW_2026-12-13.md`、`KIMI_INDEPENDENT_AUDIT_2026-12-13.md`、`KIMI_V_GATE_UNKNOWN_INDEPENDENT_REVIEW.md`、`V_GATE_UNKNOWN_F1_F3_F4_FIX.md`、`V_GATE_UNKNOWN_F5_F6_FIX.md`、`V_GATE_UNKNOWN_REPORT_FIX.md`。与独立文档审查开工时相比，多出的是该审查报告本身。所有起始跟踪和未跟踪文件（44 个）均在仓库外保存了原始副本及 SHA-256。
- 附件称交接文件为 `docs/SESSION_HANDOFF.md`，仓库实际文件为 `docs/SESSION_HANDOFF_2026-12-11.md`。产品主线沿用 0.1.0 早期 MVP 实现的阶段记录。首个诊断闭环、V Gate 首轮独立审查、后续自测与用户正式验收各有自己的证据范围。


## 修复结果

| 编号 | 修复前 | 修复后及依据 |
|---|---|---|
| A-1 | 中英文 SPEC §6.10 写成缺字段时套用 Schema 默认值，与 POLICY §3 的必填校验冲突。 | 整个 Policy 未声明时使用 §4 的完整默认实例并在报告中记录。声明了实例但缺必填字段时按 §3 记 `invalid_policy`，禁止补值。两版语义一致。`policy.py` 的完整内置实例与 POLICY §1 相同。 [英文 SPEC](../SPEC.md#610-verification-policy-provenance) · [中文 SPEC](../SPEC.zh-CN.md) · [POLICY](../POLICY.md) |
| A-2 | MANIFEST §10.2 以缺少 `lt` 的链接解释证据不足，与 §3.1、§3.3 冲突。 | `t=l` 必带 `lt`。`fs_adapter._capture_reparse_point` 在可保留的打开失败分支用 `t=o` 与 `obs` 表达，已打开后读取、校验目标失败的分支中止采集。`t=l` 与带 `obs` 的 `t=o` 配对时，`_difference` 跳过类型和目标差异，`join_manifests` 记录覆盖缺口。§1.3、§3.1、§10.2、§12.4 已对齐，三个可读取目标的原有链接 fixture 保留。 [域规范 §10.2](../MANIFEST.md#102-record-kinds) |
| A-3 | §10.1 以同一导语列出 V、T 条件，容易把信任阻断解释为 join 阻断。 | 加入 Class 列。七行 V 条件对应六个 V token，三行 T 只阻断可信结论。没有 V 阻断且 join 成功时，T 结果带诊断记录。与 §10.3.2–§10.3.4 及 `verify.py`、`compare.py`、`classify.py` 的现有分工相符。`invalid_policy` 的 T 分类来自规范，当前 CLI 使用完整默认实例。 [域规范 §10.1](../MANIFEST.md#101-preconditions) |
| B-1 | 进度页未区分已提交与工作树，缺少阶段、复评和正式验收状态。 | 加入本轮实测 Git 快照及 F1–F6 实现、自测、原独立审查、正式验收四栏。Kimi 的 `PASS WITH LIMITATIONS` 锚定首轮 V Gate 工作树。文档审查的全量复跑保留其原范围。F7 明确为缺少正式报告 schema 及完整校验，F8 明确为只有双 Manifest 向量证据。已移除 A-1 的待裁定条目。 [进度](../PROGRESS.md) |
| B-2 | §12 仍把期望哈希记为 `[PLACEHOLDER]`。 | §12.2 列明 `empty-tree` 与 `empty-file` 两份真实向量，以及其余期望根哈希待补。§12.3 记录完整 runner 待实现。 [域规范 §12.2](../MANIFEST.md#122-notation) |
| B-3 | 首个 fixture 审查标题声称权威状态，§6.3 的旧 V 类限制缺后续标注。 | 改为首个真实诊断闭环独立审查。只调整标题、归档说明，另加 2026-12-14 后续状态。原审查证据与限定结论保留。 [首个闭环审查](FIRST_FIXTURE_REVIEW.md) |
| B-4 | 交接页指向不存在的 PROGRESS 小节，并将根稳定性信号丢弃列为当前问题。 | 改链至「已知限制与待核验事项」。标注 `bda5565` 已消费 `root_unstable` 并中止不稳定采集，提交中的实现和当前实现均可定位。空观测与快照一致性的现有边界仍记录在 PROGRESS。历史正文保留。历史交接原文见项目外部档案 `stage1\handoffs\SESSION_HANDOFF_2026-12-11.md`。 |
| B-5 | PRINCIPLES §5 未收录新增审查和实现自测文件。 | 列明 Kimi 与文档审查的归档角色、V Gate 实现自测和文档修复的留档角色。PROGRESS 为唯一当前状态文件。 [文档角色](../PRINCIPLES.md) |

- **C-1 暂留。** `evidence` 的对象契约及 `evidence.policy_instance` 仍待裁定，§11 原示例保留。
- **C-2 暂留。** 0.1 合法 Policy 与合法 Manifest 都限定 SHA-256，非 SHA-256 候选仍按 §10.1 产生 V 原因。面向未来 schema 的映射保留待讨论。
- **C-3 已修订。** §12.1 和 §12.3 将用例表写为预期的运行方式，明确当前只有选定的测试和向量证据。
- **C-4 已补充。** 两份 README 同步增加独立审查、V Gate 实现与回归索引、文档修复记录。 [英文 README](../../README.md) · [中文 README](../../README.zh-CN.md)

## 未决规范问题

| 项 | 保留原因 |
|---|---|
| 1. C/I 的 `meets` | §6.6 没有定义全序。门槛满足关系须逐项定义，当前两轴仍为 `UNKNOWN`。 |
| 2. §10.4 第 11 项的结构化时间源 token | 域内 Manifest 字段已有校验。通用报告中该类错误的出口和 token 仍待裁定。 |
| 3. `time_source_outside_boundary_required: false` | 缺少边界内时间源支持 freshness、quiescence 的明确规则。默认实例使用 `true`。 |
| 4. `record.json` 存在但无法解析 | 本地实现按操作错误处理。规范仍需决定启动前置与候选无效的分界。 |
| 5. `evidence` 与 `evidence.policy_instance` | §11.6 仅定义部分证据字段。完整对象契约需独立确定。 |
| 6. 相关产品设计 | 跨域原因映射与完整报告校验依赖后续设计决定。 |

原独立审查 §7 第 1 项对应本轮明确授权修复的 A-1。上表按附件列出其余五个具体问题与相关设计项，均已登记在进度页。 [未决规范问题](../PROGRESS.md#未决规范问题)

## 验证命令与结果

从 `F:\APRIV\apriv` 执行。环境为 Windows 10.0.26200、PowerShell 7.7.0、Git 2.54.0.windows.1 和仓库虚拟环境 Python 3.11.9。`F:` 工作区和 `C:` 临时目录均为 NTFS。校验脚本与起始副本同存于仓库外，仅对 Markdown、JSON、源码文本、哈希和 Git 进行只读检查。

```powershell
$docRepairSnapshotPath = 'C:\Temp\apriv-doc-repair-start-f7e9d1f1c6174fed9e23be15f0ddb572'
.\.venv\Scripts\python.exe -B -X utf8 (Join-Path $docRepairSnapshotPath 'verify_docs.py')
.\.venv\Scripts\python.exe -B -X utf8 (Join-Path $docRepairSnapshotPath 'verify_tree.py')
git branch --show-current
git rev-parse HEAD
git rev-parse origin/main
git status --short --branch --untracked-files=all
git diff --cached --name-status
git -c core.safecrlf=false diff --stat
git -c core.safecrlf=false diff --check
rg -n -i -g '*.md' -g '!docs/reviews/**' -g '!docs/SESSION_HANDOFF*' -g '!research/**' -e 'schema default applies|Schema 默认值|缺失 Policy 字段的条文冲突仍待裁定' -e 'a link whose target was not read has no' -e '\[PLACEHOLDER\]' .
```

- `verify_docs.py` 退出 `0`。SPEC 编号标题用同一表达式统计，起始副本和交付版本均为中英文各 68 个并逐项对应。独立审查记录为 67，本轮改动未增减 SPEC 标题。§6.10 的默认实例、缺字段原因及禁止补齐三点逐句对照。通过源码 AST 对照同一默认实例的 19 个顶层字段及 20 条必填字段路径，摘要为 `sha256:bc6f9f1edb40e313de4e5ea9ad601bd63b82234bde4eac53b761ee9e4afa9c35`。
- 链接的采集、校验、join 规则与 F04–F06 文本均已对照。§10.1 的七行 V、三行 T 与 §10.3.2 一致，§11.2 原因排序原文保留。独立序列化和重算确认两个现有向量的 scope 和根哈希。
- 校验了 F1–F6 的状态表、F7/F8、六项未决问题、历史证据、`bda5565` 中的根检查及文档角色。两份 README 的 13 个索引目标和两个 PowerShell 代码块逐项相同，九份已修改文档的 31 个新增本地链接目标及锚点可定位。活跃文档的陈旧规则搜索无输出，`rg` 退出 `1` 表示无匹配。
- `verify_tree.py` 退出 `0`。35 个起始文件逐字节相同，另外 9 个均为预期 Markdown 修改。四份独立审查原文（两份 Kimi、阶段 1 原文及文档完整性审查）、既有 V Gate 记录、代码、测试、CI、构建配置、向量和研究进度均在字节核对范围内。`git diff --cached --name-status` 无输出。`git diff --check` 退出 `0`，无空白错误。新增工作记录也检查了行尾空白。
- 本轮验证覆盖文档和静态实现对照。未运行产品测试、CLI 快速开始、完整 conformance 或远端 CI。PROGRESS 中的产品实测数字来自相应的历史记录。

## 交付状态与文件清单

截至交付时，分支 `main`，`HEAD` 和本地 `origin/main` 均为 `37230329f7399ffaf690bdab923ff1f8f34e0986`。暂存区为空，工作树共 18 个未暂存修改、7 个未跟踪文件。以下增减是与起始工作树副本逐文件执行 `git diff --no-index --numstat --ignore-cr-at-eol` 的结果。

| 本轮文件 | 工作树状态 | 新增 / 删除 |
|---|---|---:|
| `README.md` | ` M`，起始已有改动 | +2 / −0 |
| `README.zh-CN.md` | ` M`，起始已有改动 | +2 / −0 |
| `docs/MANIFEST.md` | ` M`，起始已有改动 | +27 / −25 |
| `docs/PRINCIPLES.md` | ` M`，起始已有改动 | +5 / −3 |
| `docs/PROGRESS.md` | ` M`，起始已有改动 | +37 / −4 |
| `docs/SESSION_HANDOFF_2026-12-11.md` | ` M`，本轮新增修改 | +1 / −1 |
| `docs/SPEC.md` | ` M`，起始已有改动 | +3 / −1 |
| `docs/SPEC.zh-CN.md` | ` M`，起始已有改动 | +3 / −1 |
| `docs/reviews/FIRST_FIXTURE_REVIEW.md` | ` M`，本轮新增修改 | +4 / −5 |
| `docs/reviews/DOC_REPAIR_2026-12-14.md` | `??`，本轮新增文件 | 未跟踪 |

本轮九个已跟踪文件合计 `+84 / −40`。完整工作树的 `git diff --stat` 包含此前已有改动，未跟踪文件另见 `git status`。

```text
 README.md                            |   4 +-
 README.zh-CN.md                      |   4 +-
 docs/MANIFEST.md                     | 115 ++++++---
 docs/PRINCIPLES.md                   |  10 +-
 docs/PROGRESS.md                     |  52 +++-
 docs/SESSION_HANDOFF_2026-12-11.md   |   2 +-
 docs/SPEC.md                         |  10 +-
 docs/SPEC.zh-CN.md                   |  10 +-
 docs/reviews/FIRST_FIXTURE_REVIEW.md |   9 +-
 research/windows/PROGRESS.md         | 365 ++++++++++++--------------
 src/apriv/baseline.py                |  91 +++++--
 src/apriv/classify.py                |  47 ++--
 src/apriv/cli.py                     |   7 +-
 src/apriv/compare.py                 | 166 ++++++++++--
 src/apriv/manifest.py                |  86 ++++---
 src/apriv/report.py                  | 149 +++++++----
 src/apriv/verify.py                  |  79 +++---
 tests/test_verify.py                 | 483 ++++++++++++++++++++++++++++++++++-
 18 files changed, 1239 insertions(+), 450 deletions(-)
```

本轮只修改 Markdown，未修改产品代码，未执行 commit 或 push。待用户审阅本轮文档 diff。V Gate 后续修复仍待逐项独立复评与正式验收，F7/F8 及完整 conformance 的边界见进度。 [当前状态](../PROGRESS.md)
