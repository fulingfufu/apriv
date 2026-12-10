# APRIV 进度备忘

> 只记当前状态和下一次从哪里开始。详细证据见 `docs/reviews/`，决策理由待写 `docs/DECISIONS.md`。

## 现在在哪

- 分支 `main`，HEAD `59dacd3`「Create PROGRESS.md」（本文件入库那次），已推送（ahead/behind 0/0）。
- 工作区以 `git status` 为准；截至本记录更新时，未提交的只有 README 中英拆分与状态修订。
- 测试：`.\.venv\Scripts\python.exe -m pytest -q` → 145 passed, 1 skipped（skip 是本机没符号链接权限，属正常）。

## 已完成

采集侧全部做完：基线采集 MVP（`ff0b7e1`）、P0-1 根路径与重解析点（`68479f9`）、P0-2 切片 1 目录句柄枚举（`dd3aa7e`+`7e34839`）、切片 2 文件哈希句柄绑定（`9932ffc`）、切片 3 ignored 子树计数（`71d5a96`）。

## 没做完（明天要动的）

1. **验证链路还是空壳**：`verify` / `compare` / `classify` / `policy` / `report` 全是 docstring，`apriv verify` 直接返回 2。PASS / DRIFT / UNKNOWN 现在产不出来。
2. **fixture 只有 2 个向量**：`MANIFEST.md` §12.3 定义了 F01–F28，`conformance/` 只有 empty-tree / empty-file；E/F 按规范声明为缺口。
3. 基线可信度评估未实现（记录里固定 `trust_status: not_evaluated`）。

## 明天从哪开始

**第一件事：核对，不写代码。** 把 `SPEC.md` §9/§10、`MANIFEST.md` §10–§12 与 `conformance/`、测试里的 fixture 现状对一遍，确认验证链路真正要覆盖什么，再排实施顺序。

具体两步：

1. **核对 F01–F28 的现状**：哪些已经有期望值、哪些只是规范表格里的 `[PLACEHOLDER]`、哪些依赖本机没有的能力（如符号链接、权限变更），据此**确定首批验收范围**——不预设先做哪几个。
2. 依据核对结果确定验证链路的实施顺序（先跑通哪一段、用什么当验收），再接可信度评估。

## 范围说明

**区域化结果暂不纳入 v0.1.0**：`MANIFEST.md` §11 目前是"一次验证一个 `result`"，多区域就按多次验证、多份报告处理；不为此改规范，也不在 v0.1.0 内实现"一份报告多结果"。

## 别踩的坑

- 状态描述已全部同步（2026-12-11 本轮）：README 中英两版、`SPEC.md`/`SPEC.zh-CN.md` 的"项目阶段/实现状态"横幅、`MANIFEST.md`/`POLICY.md` 的 `Status` 横幅。若在别处看到"仅有规格 / 没有实现"，按过时处理。
- P0-1 / 切片 1 / 切片 2 的独立审查结论原件不在仓库里，只有对话转述；写对外材料时按"待核实"处理。
- `docs/reviews/` 目前是空目录（原 `P0-2-third-slice-review.md` 已不在仓库内，需另行确认是否还需要保留）；审查材料本身是"审查输入"，不是"审查通过"证据。
- 未提交的改动不要 `commit`/`push`，除你明确要求。
