# APRIV 首个真实诊断闭环独立审查

> 审查日期为 2026-12-13。本文归档 `eb84875` 收录的首个普通文件闭环独立审查，保留当时的提交、测试和结论。审查者独立于实现工作。 [当前进度](../PROGRESS.md)

## 1. 总体验收结论

**结论：通过限定范围验收，建议接受本轮实现。**

已完成并可独立复现的范围是：在 Windows/NTFS 的非空目录中，对一个真实普通文件完成 `capture → compare → classify → report`。文件从 `alpha\n` 同尺寸原地改写为 `omega\n` 后，报告为：

- `comparison.performed = true`
- `comparison.outcome = DIFFERENCES`
- 一条由双侧真实 SHA-256 不同产生的 `CONTENT_CHANGED`
- `result = UNKNOWN`
- `diagnostic_only = true`

本轮没有发现通过绕过默认 Policy、硬编码文件差异、伪造哈希或把整体操作失败包装成 verdict 来制造上述结果的证据。未修改对照实验得到 `MATCH + UNKNOWN`，也说明 `DIFFERENCES` 并非固定输出。

**这不是可信 `PASS`／`DRIFT` 的验收，也不是完整文件保护能力或完整 0.1 conformance 的验收。** 当前分类器是固定内置默认 Policy 下的诊断专用路径；基线信任、受保护引用、控制、隔离和静止性均未建立，因此 `UNKNOWN` 是诚实结果，不能表述为“完整性验证通过”。

## 2. 审查基线与证据口径

### 2.1 Git 实际状态

- 审查开始时工作树干净，`HEAD = bda5565db23a31446937d40e0ff4e5e244e58302`（`fixture！`），父提交为 `7ce94261ffd953015bcfa7432253ad6228f74a72`。
- 实现变更已经存在于 `bda5565`，并非未提交工作树 diff；审查时 `main` 与 `origin/main` 均指向该提交。
- 实际审查了 `git diff HEAD^ HEAD`：19 个文件，598 行新增、149 行删除；核心变化位于 `compare.py`、`classify.py`、`policy.py`、`verify.py`、`report.py`、`cli.py` 和 `fs_adapter.py`。
- `tests/test_fs_adapter.py` 在本提交中只有注释改写，没有删除或放宽断言；`tests/test_cli.py` 将旧 verify 空壳断言改为参数检查。
- 原 PROGRESS 末尾“变更留在工作树，待决定是否提交”已不符合审查时的仓库事实，本次已更正。
- 本次独立审查只覆写本文件，没有修改核心实现或测试，没有执行 commit、push。

### 2.2 证据分级

- **实测**：审查者在本机重新运行测试和独立子进程 CLI 实验，结果见第 4、5 节。
- **代码核验**：对未逐一构造运行场景的边界，只按实际代码说明，不把代码推断写成实测。
- **父提交与历史声明**：审查者已在仓库外解包父提交 `7ce9426` 并以其源码复跑，实测 `145 passed, 1 skipped`。实现者原先的手工 CLI 复跑没有随仓库提供原始日志，不单独作为接受依据；进程独立性以本轮重新取得的子进程证据为准。

## 3. 逐项验收结果

| # | 审查项 | 结论 | 实际证据与边界 |
|---|---|---|---|
| 1 | 完整默认 Policy、硬编码与 fail-closed | **通过（限诊断路径）** | `policy.py:8-32` 的 19 个顶层字段与 `POLICY.md` §1 实例逐值相等；实测代码、文档和报告三者相等，Policy digest 为 `sha256:bc6f9f1edb40e313de4e5ea9ad601bd63b82234bde4eac53b761ee9e4afa9c35`。`verify.py:24-58` 依次执行加载基线、重采集、比较、分类和报告。`compare.py:18-20,39-61` 根据实际记录产生结果。`classify.py:58-60` 固定返回诊断 `UNKNOWN`，但只在已收集的 T 类原因非空时返回，否则抛错；它不是通用 PASS/DRIFT 分类器，也未形成可信结论捷径。 |
| 2 | 真实 fixture、基线、原地修改、再次采集 | **通过** | `tests/test_verify.py:23-37` 创建 `payload/state.bin` 并调用真实 capture；`:40-49` 以 `r+b` 将 6 字节 `alpha\n` 改成 6 字节 `omega\n`；verify 使用保存的 scope 重新扫描。审查者又在仓库外以 `python -m apriv` 子进程独立重复了该过程。 |
| 3 | 双侧 SHA-256 与 CONTENT_CHANGED | **通过** | `fs_adapter.py:822-893` 从已验证身份的打开句柄循环 `ReadFile`，直接更新 `hashlib.sha256`；`compare.py:53-57` 在同尺寸且双侧均有 `h` 时比较哈希。独立实验中报告哈希与审查者从 fixture 字节另算的哈希完全一致，见第 5 节。 |
| 4 | DIFFERENCES、UNKNOWN、diagnostic_only | **通过** | `Comparison.outcome` 仅由 `discrepancies` 是否为空决定；coverage gap 不伪装成内容差异。默认路径存在受保护引用和基线维度等 T 类阻断，所以完成 join 后为 `UNKNOWN + diagnostic_only=true`。未修改对照得到 `MATCH + UNKNOWN`，修改后两次均为 `DIFFERENCES + UNKNOWN`。 |
| 5 | 两次独立 CLI 的原因顺序稳定性 | **通过** | 两次独立的 `python -m apriv verify` 进程均退出 `2`，差异条目、覆盖缺口、结果和完整原因序列相同。比较的是语义投影，不声称含随机 report id 和时间戳的整份报告字节相同。基线 `record.json` 与 `manifest.json` 在两次运行前后字节不变，目录中也没有新增文件。 |
| 6 | 读取失败时 obs 与 COVERAGE_GAP | **通过** | `fs_adapter.py:1251-1282` 在可记录的文件读取失败中保留 `p/t/s`，写入 `obs` 且不写 `h`；`compare.py:56-57,82-83` 不在缺一侧哈希时发明内容差异，并独立生成 gap。真实 Windows 字节范围锁实测返回 `winerror=33`，观测为 `obs=io_error`，结果为 `MATCH + UNKNOWN`、一条 `COVERAGE_GAP`、零条 discrepancy，P 类原因含 `coverage_gap`。这里的 MATCH 只表示没有已确认差异，不表示内容相同。 |
| 7 | Manifest 无法形成、整体 join 失败时无 verdict | **通过（所测分支）** | 空观测在 `expect_empty_root=false` 下无法形成合法 Manifest，独立 CLI 退出 `1`、stdout 为空。另在两个 Manifest 均重新验证成功后注入 join `OSError`，仍退出 `1`、stdout 为空。定向测试还覆盖已存 Manifest 的 `root_hash` 损坏和根不稳定信号，均为退出 `1`、无报告。`cli.py:67-75` 只有 `verify_workspace` 完整返回后才打印报告。 |
| 8 | 10 项定向测试与全量测试 | **通过，但不以数量代替正确性** | 审查者实测定向命令为 `10 passed`，全量为 `151 passed, 1 skipped`，无 failed。10 项由 `test_verify.py` 的 6 个收集用例和 `test_cli.py` 的 4 个用例组成，并非 10 个不同的端到端场景；其中 verify 文件新增 6 个收集用例。关键结论另有独立 CLI、未修改对照、真实锁和哈希复核支持。 |
| 9 | 符号链接跳过原因 | **通过（跳过的理由成立；功能未验）** | 全量输出唯一 skip 位于 `tests/test_fs_adapter.py:339`：`os.symlink` 抛出 `WinError 1314`，中文为“客户端没有所需的特权”。这是环境权限限制，不是把失败测试标记为通过。既有合成 reparse buffer 解码测试通过，但不能替代真实符号链接端到端验证。 |
| 10 | PROGRESS 准确性 | **本次覆写后通过** | 已区分实测、代码核验和未验证声明，记录限定结论、真实限制、Git 实际状态及未完成事项。原文的 Git 工作树状态已过时，现已更正；“改动前 145 passed，1 skipped”已由审查者在仓库外的父提交副本上复跑确认。 |

## 4. 本轮独立测试证据

环境实测为 Windows `win32`、Python 3.11.9、pytest 9.2.0；`tempfile.gettempdir()` 为 `C:\Temp`。通过 Win32 `GetVolumeInformationW` 直接查询，`C:\` 与 `F:\` 均为 NTFS。

在 `F:\APRIV\apriv` 执行：

```powershell
.\.venv\Scripts\python.exe -m pytest --collect-only -q tests/test_verify.py tests/test_cli.py
.\.venv\Scripts\python.exe -m pytest -q tests/test_verify.py tests/test_cli.py
.\.venv\Scripts\python.exe -m pytest -q
```

实测结果：

```text
10 tests collected
10 passed in 0.42s
151 passed, 1 skipped in 1.29s
```

另以 `git archive HEAD^` 将父提交解包到仓库外，在隔离模式下把该副本的 `src` 置于导入路径首位，并确认实际导入的是父提交源码后运行全量测试：

```text
145 passed, 1 skipped in 1.38s
```

父提交复跑日志保存在 `C:\Temp\opencode\apriv-parent-7ce9426-7yt3mj8c\pytest.log`。当前与父提交的唯一 skip 原始摘要均为：

```text
SKIPPED [1] tests\test_fs_adapter.py:339: Windows symlink creation is unavailable:
[WinError 1314] 客户端没有所需的特权。
```

10 项定向测试的具体构成：

| 文件 | 数量 | 覆盖内容 |
|---|---:|---|
| `tests/test_verify.py` | 6 | 同尺寸真实改写及两次验证；真实读取失败；`invalid_manifest`、`empty_workspace`、`join_failure`、`unstable_root` 四个失败参数 |
| `tests/test_cli.py` | 4 | help 列命令；verify 必须显式给出 root/baseline；真实 capture CLI 成功及保存基线；capture 失败不返回 created |

这些测试本身仍有边界：`test_verify.py` 中两次验证是在同一 pytest 进程内调用 `main()`，不能单独证明进程独立性，第 5 节的独立子进程实验才提供该证据；join 失败和根不稳定是注入场景，不是自然硬件故障；通用 compare/classify 没有独立的完整矩阵测试。因此“151 passed”不是完整规范符合性的证明。

## 5. 独立 CLI 与真实文件实验记录

实验没有调用测试 fixture 的预期报告来代替验证，而是从 `C:\Temp\opencode` 新建真实目录，通过独立 `python -m apriv` 子进程执行。审查者另用 Python `hashlib` 对实际 fixture 字节计算预期 SHA-256，并解析每次 stdout。

证据目录：`C:\Temp\opencode\apriv-acceptance-6xmaasio`

- `summary.json`：主 fixture、未修改对照、两次修改后运行及哈希摘要。
- `report1.json`、`report2.json`：两次修改后的完整报告。
- `locked-report.json`：真实字节范围锁下的完整报告。
- `failure-summary.json`：非法已存 Manifest、join 注入失败、空观测的输出与退出码摘要。

### 5.1 主 fixture 与对照

| 操作 | 退出码 | 实测结果 |
|---|---:|---|
| capture `alpha\n` | 0 | 基线保存并读回成功 |
| 修改前 verify 对照 | 2 | `MATCH + UNKNOWN`，零 discrepancy、零 gap |
| `r+b` 原地写入 `omega\n` 后第 1 次 verify | 2 | `DIFFERENCES + UNKNOWN`，一条 `CONTENT_CHANGED`、零 gap |
| 修改后第 2 次独立 verify | 2 | 与第 1 次的比较、差异、gap、结果及原因序列一致 |

两侧文件均实测为 6 字节，报告中的哈希为：

```text
baseline alpha\n = sha256:b6a98d9ce9a2d9149288fa3df42d377c3e42737afdcdaf714e33c0a100b51060
observed omega\n = sha256:3eeb0cea8bf176427633a47a62ee8c813844d574d48554a0d715e12dcbbaeda6
```

两次修改后报告的原因顺序均为：

```text
integrity_reference
unsigned_baseline
baseline_dimension:capture_context
baseline_dimension:completeness
baseline_dimension:integrity
baseline_dimension:provenance
baseline_dimension:relevance
control_level
isolation_level
quiescence
```

首因 `integrity_reference` 与 `result_reason` 一致。两次报告还包含两侧 Manifest、基线记录、完整 Policy 实例和摘要，足以复核上述差异计算；这些材料不构成受保护外部引用。

### 5.2 读取失败与整体失败

| 场景 | 实测结果 |
|---|---|
| 修改后的文件被真实 Windows 字节范围锁锁住 | verify 退出 `2`；`MATCH + UNKNOWN`；观测条目为 `{"p":"payload/state.bin","t":"f","s":6,"obs":"io_error"}`；collection issue 含 `winerror=33`；一条 gap、零 discrepancy；末尾 P 类原因依次为 `coverage_gap`、`control_level`、`isolation_level`、`quiescence` |
| 已存 Manifest 的 `root_hash` 被改坏 | 退出 `1`；stdout 空；stderr 含 `root_hash mismatch` |
| 两个 Manifest 验证成功后注入 join `OSError` | 退出 `1`；stdout 空；stderr 含注入错误 |
| 删除最后一个文件及目录，使当前 scope 下观测为空 | 退出 `1`；stdout 空；stderr 含 `empty entries require explicit expect_empty_root=true` |

这些结果支持当前 fail-closed 出口，但不把注入测试夸大为自然 I/O 故障覆盖率。

## 6. 未通过项、证据不足项与处理分级

### 6.1 本轮限定范围内的未通过项

**无。** 审查前 PROGRESS 的 Git 状态不准确属于文档问题，已在本次覆写中更正；未发现需要推翻首个普通文件诊断闭环结论的实现缺陷。

### 6.2 证据不足或未实际验证

1. **通用比较与分类矩阵未验收。** 本提交没有针对所有 `REMOVED_SINCE_BASELINE`、`RESIDUAL`、`TYPE_CHANGED`、`LINK_CHANGED`、路径碰撞、scope mismatch 等分支的定向运行证据；`MANIFEST.md` 所示“尺寸不同且一侧带 `obs`，同一路径同时产生 `CONTENT_CHANGED` 与 `COVERAGE_GAP`”也只有代码路径支持，现有测试未直接断言。代码存在不等于这些场景已实测。
2. **真实符号链接未验证。** `WinError 1314` 的 skip 合理，但合成 buffer 测试不能证明真实链接闭环。
3. **并发写入和原子快照能力未验证。** 当前只检查读取前后的部分元数据，代码和报告均承认同尺寸原地并发写入可能延迟元数据更新；不能据此声称快照一致性或完整 quiescence。
4. **临时实验目录不是版本化测试日志。** 第 4、5 节保留了本机可复核材料，但其生命周期由本机临时目录管理；本文件记录的是审查时实际观察结果。

### 6.3 必须修复与可暂缓事项

> **后续状态（2026-12-14）**　下方事项按原审查时点保留。当前工作树已有 V 类 `UNKNOWN / NOT_PERFORMED` 报告，覆盖可读但非法的 Manifest 候选、路径碰撞等情形。根和 scope 不匹配的证据来自双 Manifest 向量。正式验收状态见进度。V Gate 实现记录原文见项目外部档案 `stage1\reviews\V_GATE_UNKNOWN_REPORT_FIX.md`。 [当前进度](../PROGRESS.md#v-gate-实现与验收)

**阻塞本轮限定验收的必须修复项：无。**

以下事项可以暂缓，但必须继续保持为明确限制；若后续声称相应能力，它们就成为该声称的验收前置条件：

- 可信 `PASS`／`DRIFT`、自定义 Policy 加载与严格校验、通用无 T 类阻断的分类路径尚未实现。
- 已存、可读但非法 baseline 当前经 `load_baseline` 走操作错误出口；尚未实现 `MANIFEST.md` §10.1／§10.3.4 所述 `invalid_manifest` 等 V 类 UNKNOWN 报告。scope mismatch 和路径歧义也由 `ComparisonError` 退出。它们保持 fail-closed，但不能称为完整 V 类报告语义。
- 末文件删除造成空观测时，当前 scope 的 `expect_empty_root=false` 使采集失败；`expect_empty_root` 与空根语义问题仍在。
- ADS 与硬链接只有类别级域外披露，没有逐对象探测或内容验证；符号链接目标读取失败的表示边界仍在。
- 根稳定性已消费原信号并在根不稳定时失败，但元数据稳定性检查不等于快照；控制、隔离、quiescence 和基线存储写边界均未建立。
- 原 0.1 conformance fixture 集、其他比较边界及完整 `MVP-WIN` 验收集未在本轮验收。

## 7. 接受建议与交接

**建议接受 `bda5565` 所述的首个真实 Windows/NTFS 普通文件诊断闭环。** 接受含义仅限：真实采集、真实内容哈希、实际 join、默认 Policy 下诊断分类和报告已连通，并在本轮独立复验中得到预期的 `DIFFERENCES + UNKNOWN`。

不得把本次接受扩大解释为：可信恢复判定已经完成、默认 Policy 可以 PASS、差异已经是可信 DRIFT、ADS／硬链接已受保护，或全部规范与 conformance 已通过。

本轮审查未修改核心实现、未提交、未推送。现在停止，等待用户审阅。
