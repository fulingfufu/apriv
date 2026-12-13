# APRIV 进度备忘（权威状态文件 · 产品主线）

> 记录**当前状态**与**下一步从哪里开始**，不做历史日志；每次更新**完整覆写**。
> **最后更新**：2026-12-13（文档原则对齐轮）

---

## 1. 现在在哪

- **当前目标**：做出 MVP 核心链路 —— `capture → compare → classify → report`，用一个真实 fixture 跑通并正确输出 `PASS` / `DRIFT` / `UNKNOWN`。
- **最高指导**：[docs/PRINCIPLES.md](PRINCIPLES.md)（五条开发原则 + MVP 范围 + fail-closed 底线）。与其他文档冲突时以它为准。
- **本轮性质**：**文档对齐**（把原则并入文档、修正与实际实现不符之处）。**未改产品代码、未推进实现、未 commit**。
- **实现现状一句话**：采集侧做完；`compare` / `classify` / `policy` / `report` / `verify` 仍是空壳，`apriv verify` 返回 2。

## 2. 本轮（2026-12-13 文档原则对齐轮）做了什么

1. 新增 `docs/PRINCIPLES.md`：五条原则原文、MVP 唯一目标与"可运行"四条判据、**默认策略下 PASS 不可达**的事实与处理方式、明确不在当前范围的清单、五条 fail-closed 底线、文档角色表、修订纪律。
2. `README.md` / `README.zh-CN.md`（**中英成对**）：状态横幅与"项目状态"一节改写为 MVP 链路口径；把 USN/VSS/签名/外部锚定/数据库/多 Agent 单列为"**当前范围之外、本就不存在**"；文档索引补 `docs/PRINCIPLES.md`。
3. `docs/SPEC.md` / `docs/SPEC.zh-CN.md`（**中英成对**，各 +1 行）：状态横幅补"当前 MVP 范围"，指向 `docs/PRINCIPLES.md`。**规范条文未改。**
4. `docs/SESSION_HANDOFF_2026-12-11.md`：顶部加**历史标注**——其三批整改顺序与"须先取得 GPT 裁定"属历史流程，不再作为当前阻塞/开工前置；其中仍成立的技术事实继续有效。
5. 本文件完整覆写。
6. **未改**：`docs/MANIFEST.md`、`docs/POLICY.md`（其状态横幅已如实写明"验证链路未实现"，无需改）、`docs/reviews/kimi-stage1-final.md`（审查原文不改）、`research/windows/PROGRESS.md`（并行研究线，不得改）、`src/`、`tests/`、`conformance/`。

## 3. 修改文件清单（本轮，全部为文档）

| 文件 | 动作 | 行数 | 修改后 sha256（前 12 位） |
|---|---|---|---|
| `docs/PRINCIPLES.md` | **新增** | 91 | `ed49900907e8` |
| `README.md` | 修改（状态横幅、项目状态、文档索引） | 124 | `d09ba94b1b15` |
| `README.zh-CN.md` | 修改（同上，中英成对） | 124 | `8fc38c53eabf` |
| `docs/SPEC.md` | 修改（仅状态横幅 +1 行） | 796 | `f3d70138fae7` |
| `docs/SPEC.zh-CN.md` | 修改（同上，中英成对） | 796 | `67347b71ea5d` |
| `docs/SESSION_HANDOFF_2026-12-11.md` | 修改（顶部历史标注） | 674 | `60e4ff29b831` |
| `docs/PROGRESS.md` | 完整覆写 | 125 | —（本文件自身；哈希由 `git`／`sha256sum` 现场计算，不写自引用值） |
| `docs/MANIFEST.md` | **未改** | 760 | `a10b59726dbd` |
| `docs/POLICY.md` | **未改** | 224 | `9db76afd073d` |

> 中英成对校验：`README.md` 与 `README.zh-CN.md` 同为 124 行；`SPEC.md` 与 `SPEC.zh-CN.md` 同为 796 行。
> 上一轮（及更早）文档中记录的四份规范哈希属于**改动前**状态；以本表"修改后"为准比较本轮差异。

## 4. MVP 当前状态（实施视角）

| 环节 | 实现 | 代码位置 | 说明 |
|---|---|---|---|
| capture | **已实现** | `src/apriv/fs_adapter.py`、`manifest.py`、`baseline.py` | 钉住目录句柄枚举、128 位身份绑定、同句柄哈希、忽略子树计数 |
| compare | **空壳** | `src/apriv/compare.py`（1 行 docstring） | 无 join、无记录生成 |
| classify | **空壳** | `src/apriv/classify.py`（5 行） | 无四组合表、无原因收集 |
| policy | **空壳** | `src/apriv/policy.py`（4 行） | 无校验、无默认实例 |
| report | **空壳** | `src/apriv/report.py`（1 行） | 无报告序列化 |
| verify | **空壳** | `src/apriv/verify.py`（4 行）；`cli.py:66` `return 2` | 端到端不可用 |

**结论**：MVP 的"可运行闭环"**尚未成立**；本轮只做文档对齐，**没有**推进实现。

## 5. 尚未解决、且确实影响 MVP 的问题（必须保留处理）

> 只列会直接影响 MVP 的**正确性、fail-closed 行为或结论可信度**的问题。其余（未来架构、形式完善、非 MVP 能力）不在本表，也不作为阻塞。

| # | 问题 | 影响 | 位置／依据 |
|---|---|---|---|
| M-1 | **空 `entries` 语义缺陷（末文件删除拿不到 DRIFT）** | 采集层对空树抛 `CaptureError`、向量层判 `invalid_manifest`，"回滚把唯一文件删掉"退化为操作错误 ⇒ fail-closed 与 DRIFT 判断都错 | `fs_adapter.py:1327-1330`；`MANIFEST` §10.1 L360、§2.4；核查报告 F-17 |
| M-2 | **`expect_empty_root` 锁在 `scope` 里** | 观测端无法在不触发 `scope_mismatch` 的前提下表达"根可枚举但为空" | `MANIFEST` §4.1 L181/L188 |
| M-3 | **根目录稳定性信号被丢弃** | 采集期间根下增删不披露 ⇒ 混合状态可被当成干净树 | `fs_adapter.py:1319`（`_root_unstable` 无使用） |
| M-4 | **`lt` + `obs` 无合法表示（P1-05）** | 链接目标读失败只能靠"改类型"绕开，语义被悄悄改写，可能误出 `TYPE_CHANGED` | `MANIFEST` §3.1 L101 ↔ §10.2 L404；`fs_adapter.py:1027-1036` |
| M-5 | **部分失败无 reason token（P1-03）** | 合法 UNKNOWN 可能出现空原因，或该阻断 PASS 的条件没 token ⇒ 判定不可复核 | `MANIFEST` §10.4、§11.2；核查报告 F-06 |
| M-6 | **SPEC 与 POLICY 对"缺字段"规定相反（P1-01）** | 同一输入在两侧分别"套默认"与"判非法"，MVP 无法给唯一结论 | `SPEC` L359 ↔ `POLICY` §3 L86 |
| M-7 | **ADS / 硬链接当前完全不可见** | 存在命名流或外部硬链接时既不探测也不披露 ⇒ 可能把不可见状态当 MATCH | `fs_adapter.py` 无 `FileStreamInformation`；`NumberOfLinks` 定义于 `:589` 未使用 |
| M-8 | **基线存储"根外"检查是纯词法判断** | 无法证明"被评估方无写路径"；报告里的 arrangement 只能是 `declared_only` | `baseline.py:30-31`、`:150` |

**处理纪律**：以上八项都要在 MVP 阶段解决或**显式披露**（能披露的先披露，不隐瞒）。它们与"跑通优先"不冲突——跑通可以先用 `UNKNOWN` 如实报告，但**不得**用模糊措辞把 M-1/M-3/M-7 掩盖过去。

## 6. 明确不在当前范围（如实标注"不存在"，不转为工作要求）

USN 一致性采集、VSS 快照、签名锚点与密钥管理、外部锚定、权限域（DACL/Owner）比较、ADS 内容验证、数据库、多 Agent 协作、0.2 文档族与 46 行 `MVP-WIN` 验收集。

- 它们在 `docs/PRINCIPLES.md` §3 有逐项状态表（全部"不存在／未实施"）。
- `README` 已把它们单列为"当前范围之外、本就不存在"，**不要读成待办**。
- `F:\APRIV\` 下的统一稿 v1.0/v1.0.1 与 KIR 报告属**设计稿与外部审查材料**，不构成当前 MVP 的阻塞清单；其中的 Q/V 清单只在做对应能力时才需要打开。

## 7. 关于 PASS 的诚实说明

`MANIFEST` §8.1 规定 0.1.0 不得把 `integrity` 记为 `established`，默认策略又要求受保护完整性引用。因此：

- **默认策略**下，MVP 跑通后的诚实结果是 `UNKNOWN`（原因含 `integrity_reference`/`unsigned_baseline`/`baseline_dimension:*`）；
- 若要观察 PASS，必须**显式声明宽松 Policy** 并在 `limitations` 逐条列明放宽项；
- **禁止**为凑 PASS 改默认策略或伪造锚点。

## 8. 下一步（唯一）

1. 由用户审阅本轮文档 diff 并决定是否 commit（**DSH 不自行提交**）。
2. 用户确认后，把本轮文档与 `docs/PRINCIPLES.md` 交 **Kimi 独立审查**；审查范围仅限三类：违反开发原则、影响 MVP 实现/验证/可信度、文档与实现的事实冲突。审查材料清单见 `F:\APRIV\APRIV_KIMI_REVIEW_MATERIALS_DOCS_ALIGNMENT.md`。
3. 审查通过后，才进入 MVP 实现（`compare → classify → report → verify`），按"M-1……M-8"逐项处理，期间不引入 USN/VSS/签名等非 MVP 能力。

## 9. 当前 Git 状态（本轮实测）

```
repo   : F:\APRIV\apriv
branch : main
HEAD   : 51dda0f0835957ca408f0a3438a40b12d32eaea2  ("1213"，2026-12-13 02:50:27)
status : M  README.md
         M  README.zh-CN.md
         M  docs/SPEC.md
         M  docs/SPEC.zh-CN.md
         M  docs/SESSION_HANDOFF_2026-12-11.md
         M  docs/PROGRESS.md
         ?? docs/PRINCIPLES.md
```

- 本轮**未**执行任何 Git 写操作；提交由用户完成。
- `src/`、`tests/`、`conformance/`、`research/windows/` **均未改动**。

## 10. 交接状态

| 项 | 状态 |
|---|---|
| 文档与原则 | 已对齐（PRINCIPLES 新增，README 中英、SPEC 中英、SESSION_HANDOFF 标注，PROGRESS 覆写） |
| 正式规范条文 | 未改（仅 SPEC 状态横幅 +1 行，中英成对） |
| 产品代码 | 未改 |
| MVP 实现 | 未推进（verify 仍返回 2） |
| 历史材料 | 保留；`reviews/kimi-stage1-final.md` 原文未动 |
| 待用户 | 审阅 diff、决定 commit、决定是否交 Kimi 审查 |
| 已知 MVP 阻塞 | M-1～M-8（见 §5），其中 M-1/M-3/M-7 属"必须披露或必须修"的硬项 |

---

`MVP = capture → compare → classify → report — DOCS ALIGNED — IMPLEMENTATION NOT STARTED`
