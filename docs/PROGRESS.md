# APRIV 进度备忘（权威状态文件 · 产品主线）

> 记录当前状态与交接位置，每轮完整覆写。
> 最后更新于 2026-12-13（MVP 首个真实比较闭环）。

## 当前状态

本轮从 `F:\APRIV\apriv` 的干净工作树开始，HEAD 为 `7ce94261ffd953015bcfa7432253ad6228f74a72`。按开发原则与本轮任务转述的 Kimi 定点意见实施。首个真实普通文件 fixture 已跑通 `capture → compare → classify → report`。

Fixture 在非空 NTFS 工作区创建 `payload/state.bin`，先把 `alpha\n` 采集为基线，再原地覆写为 `omega\n`。两侧均为 6 字节。`verify` 加载已保存的基线记录和 Manifest，用相同 scope 重新采集，按 `p` 配对后凭两侧实际 SHA-256 产生一条 `CONTENT_CHANGED`。默认 Policy 下得到 `comparison.performed = true`、`comparison.outcome = DIFFERENCES`、`result = UNKNOWN` 和 `diagnostic_only = true`。

报告将文件差异列在 `discrepancies`，将受保护引用、基线维度和其他门槛列在 `result_reasons`。首因是 `integrity_reference`。报告提供基线记录、两侧 Manifest、完整 Policy 实例和摘要，供离线复核。基线选择与存储读回校验只确认选中的参考及其内部一致性。

## 本轮变更

- `compare.py` 实现校验后的路径 join。差异与覆盖缺口独立记录，同尺寸文件必须有双侧哈希才能产生内容差异。发现 scope 不同或路径有歧义时退出操作。
- `policy.py` 接入 `POLICY.md` §1 的完整默认实例，`classify.py` 按 `MANIFEST.md` §11.2 收集和排列适用的原因。当前路径以本地读回和采集为证据，基线信任门槛未满足。
- `verify.py`、`report.py` 和 `cli.py` 接通工作区重采集与 JSON 报告。`apriv verify --root ROOT --baseline RECORD` 使用显式选择的 `record.json`。成功生成诊断性 `UNKNOWN` 时 stdout 含报告、退出码为 `2`。整体操作失败时 stderr 含错误、退出码为 `1`，无报告及 verdict。
- `fs_adapter.py` 消费原已计算的根目录不稳定信号。检测到根扫描不稳定时抛出 `CaptureError`。可合法记录的普通文件读取失败仍保留 `obs` 和枚举大小，由 join 形成 `COVERAGE_GAP` 并贡献 `coverage_gap` 原因。
- `tests/test_verify.py` 新增真实同尺寸覆写、实际文件读取失败和整体操作失败断言。`tests/test_cli.py` 将旧空壳断言改为显式基线与工作区参数检查。
- `PRINCIPLES.md` 定点澄清可记录读取失败、整体操作失败、ADS／硬链接的披露边界。中英文 README 和规范状态栏同步首个 fixture 状态。沿用现有 Manifest、Policy、报告版本及 canonical/hash 契约。

## 实际执行结果

测试环境为 Windows、NTFS（`C:\Temp`）、Python 3.11.9 和 pytest 9.2.0。以下命令在 `F:\APRIV\apriv` 运行。

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_verify.py tests/test_cli.py
.\.venv\Scripts\python.exe -m pytest -q
```

| 验证 | 实测结果 |
|---|---|
| 改动前全量回归 | 145 passed，1 skipped |
| 本轮定向回归 | 10 passed。两次同尺寸验证均得到相同差异条目及原因顺序，覆盖缺口为空。基线存储字节保持一致 |
| 真实读取失败 | Windows 字节范围锁使 `ReadFile` 返回 `winerror=33`。观测条目保留 `obs=io_error`，报告为 `MATCH + UNKNOWN`，含一条 `COVERAGE_GAP`、无 `CONTENT_CHANGED` |
| 整体操作失败 | 已存 Manifest 哈希不合法、空观测不能形成当前 scope 的合法 Manifest、注入 join I/O 错误、注入根不稳定信号四种断言均通过。各次退出 `1`、stdout 为空 |
| 本轮全量回归 | 151 passed，1 skipped，0 failed |
| 独立命令行复跑 | 实际运行 `python -m apriv capture` 一次、`python -m apriv verify` 两次，退出码分别是 `0`、`2`、`2`。两份报告的比较结果、单条差异、覆盖缺口和完整原因序列相同 |

全量回归唯一跳过项为既有的符号链接测试。Windows 返回 `WinError 1314`，当前账号缺少创建链接的权限，属环境限制。新增真实 fixture 在非 Windows 平台标记为不适用，本机所有新增用例均实际执行。

两次 CLI 报告的原因顺序均为 `integrity_reference`、`unsigned_baseline`、`baseline_dimension:capture_context`、`baseline_dimension:completeness`、`baseline_dimension:integrity`、`baseline_dimension:provenance`、`baseline_dimension:relevance`、`control_level`、`isolation_level`、`quiescence`。

## 尚未覆盖与已知事项

首个普通文件诊断闭环已完成。可信 `PASS`／`DRIFT`、自定义 Policy 校验、其他比较边界及原 0.1 conformance fixture 集仍待独立实现或验证。已存基线校验沿用 `load_baseline` 的操作错误出口，尚无可读非法候选的单独 V 类报告分支。

| # | 当前状态 |
|---|---|
| M-1 | 末文件删除导致空观测时，现有 scope 与空 `entries` 约束仍使采集失败。首个 fixture 使用非空目录 |
| M-2 | `expect_empty_root` 仍绑定在 `scope` 内。空根语义未在本轮变更 |
| M-3 | 已处理根不稳定信号被丢弃的问题。检查仍受现行元数据稳定性检测边界约束 |
| M-4 | `t=l` 的链接目标读取失败仍缺少不带 `lt` 的合法表示。对降型为带 `obs` 的 `t=o`，报告保留 gap，无法区分其与链接的类型时不确认 `TYPE_CHANGED`。链接边界未纳入本轮验收 |
| M-5 | 当前诊断路径的 UNKNOWN 原因非空、顺序固定。通用 PASS 前置条件的 reason mapping 缺项仍待处理 |
| M-6 | 默认实例具备全部字段。SPEC 与 POLICY 对自定义实例缺字段的规范冲突仍在 |
| M-7 | **ADS／硬链接已有类别级域外限制声明。** 采集器没有逐对象 ADS 或硬链接数探测，报告显式保留这项限制 |
| M-8 | 现有根外存储检查无法证明评估对象没有写路径。报告将用于本次判断的摘要标为仅在报告中持有 |

完整 0.2 文档族与 `MVP-WIN` 全量验收集不属于本轮前置条件。当前实现范围见 [PRINCIPLES.md](PRINCIPLES.md)。变更留在工作树，待用户审阅决定是否提交。
