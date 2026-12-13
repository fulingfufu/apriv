# APRIV GitHub Actions CI 实施报告

实施日期为 2026-12-13。实施起点为本地 `main` 的 `eb84875f1a6169401aaae011ac65df76a82e0fc2`，起始工作树干净。只读查询确认 `origin` 的默认分支为 `main`，远端 HEAD 为 `bda5565db23a31446937d40e0ff4e5e244e58302`。本地 `main` 已有一个待推送提交 `eb84875`。

## 仓库与测试入口

- `pyproject.toml` 声明 Python `>=3.11`，构建后端为 `setuptools.build_meta`，构建依赖为 `setuptools>=68`。项目的 `test` extra 声明 `pytest>=8,<10`。
- 项目通过 `python -m pytest -q` 执行全量测试。pytest 从 `tests/` 收集用例，继承配置中的 `addopts = "-ra"`，在末尾显示包括 SKIP 原因在内的摘要。
- 本机项目环境为 Python 3.11.9 x64 和 pytest 9.2.0。新增 workflow 采用 Python 3.11 系列 x64，runner 上解析到的补丁版本和 pytest 版本会写入运行日志。

## Workflow 配置

| 项目 | 配置 |
| --- | --- |
| 文件 | `.github/workflows/windows-ci.yml` |
| GitHub Actions 名称 | `Windows CI` |
| Runner | GitHub 官方托管的 `windows-2025`，x64 |
| 触发条件 | `push`、`pull_request`、`workflow_dispatch` |
| Python | `actions/setup-python` 配置 `3.11`、`x64` |
| 依赖安装 | 在检出的仓库根目录运行 `python -m pip install ".[test]"` |
| 权限 | `contents: read`。检出时设 `persist-credentials: false` |
| Action 版本 | `checkout` v7.0.1、`setup-python` v7.1.0、`upload-artifact` v7.0.2，均固定到各自发布的完整提交 SHA |
| Job 超时 | 15 分钟 |

测试 step 使用 PowerShell 执行以下命令。

```powershell
python --version
python -m pytest --version
python -m pytest -q --junit-xml "$env:RUNNER_TEMP/apriv-pytest.xml"
```

pytest 的原始退出码决定测试 step 结果。原有 pytest 摘要同时保留 PASS、FAIL 和 SKIP 信息。测试 step 成功或失败后，workflow 都会尝试将 JUnit XML 上传为 `apriv-pytest-windows`，配置保留 30 天。若测试 step 已执行但 XML 缺失，上传 step 会报错。控制台输出随运行日志保留。

## 本地验证结果

从测试提交导出源码到 `C:\Temp\apriv-ci-eb84875-local\source`，在同一临时目录创建新虚拟环境。以 Python 3.11.9 x64 执行 `python -m pip install ".[test]"`，退出码为 `0`，安装得到 APRIV 0.1.0 和 pytest 9.2.0。随后在 Windows 本机用 PowerShell 执行 workflow 中的测试命令。`C:\Temp` 位于 NTFS 卷上。

| 验证项目 | 实测结果 |
| --- | --- |
| Workflow 静态检查 | `actionlint` 1.7.12 检查通过，退出码 `0` |
| 全量 pytest | 152 个用例。PASS 151，FAIL 0，ERROR 0，SKIP 1。pytest 退出码 `0` |
| JUnit XML | 已生成并解析，152 条用例的计数与 pytest 摘要一致 |
| Action 引用 | 三个发布标签均通过 `git ls-remote` 核对了提交 SHA，所配置的 Action 输入已与对应提交的 `action.yml` 核对 |

`tests/test_fs_adapter.py::test_symlink_and_dangling_link_targets_when_permitted` 因创建符号链接返回 `WinError 1314` 而 SKIP。该结果反映本机账号权限。托管 Runner 上的符号链接权限、用例计数和 artifact 上传结果待首次云端运行确认。

本机保留 `C:\Temp\apriv-ci-eb84875-local\install.log`、`pytest.log`、`apriv-pytest.xml` 和 `actionlint.log`。JUnit XML 与 pytest 日志来自最终一次本地命令复跑。

## 云端验证状态

**待首次 GitHub Actions 运行。** 本轮交付时，workflow 位于本地工作树，云端运行 ID、平台测试计数和 artifact 状态均待确认。仓库的公开 Actions 页已可访问，`Windows CI` 的日志和报告要在发布 workflow 后由实际运行生成。

## 修改文件清单

| 文件 | 变更 |
| --- | --- |
| `.github/workflows/windows-ci.yml` | 新增 Windows 全量测试工作流 |
| `docs/reviews/CI_IMPLEMENTATION_REPORT.md` | 新增实施报告 |

交付状态为两个新增文件待审阅，暂存区为空。

## 人工操作

1. 审阅两个新增文件和本地待推送提交 `eb84875`，随后提交并推送选定分支。`push` 或符合条件的 `pull_request` 事件会触发 workflow。workflow 进入默认分支后，有仓库写权限的用户可在 Actions 页选择 `Windows CI` 并点击 **Run workflow**。
2. 打开首个云端运行，记录运行链接、提交 SHA、runner 和实际 Python／pytest 版本。从测试日志核对 PASS、FAIL、SKIP 及原因，从 Artifacts 下载 `apriv-pytest-windows`，核对 XML 与日志的计数。

## 核对来源

```text
GitHub-hosted runners
https://docs.github.com/en/actions/reference/runners/github-hosted-runners

Manually running a workflow
https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow

APRIV Actions
https://github.com/fulingfufu/apriv/actions
```
