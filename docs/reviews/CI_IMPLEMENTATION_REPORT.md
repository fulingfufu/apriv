# APRIV GitHub Actions CI 实施报告

实施日期为 2026-12-13。实施起点为本地 `main` 的 `eb84875f1a6169401aaae011ac65df76a82e0fc2`，起始工作树干净。只读查询确认 `origin` 的默认分支为 `main`，远端 HEAD 为 `bda5565db23a31446937d40e0ff4e5e244e58302`。实施开始时本地 `main` 比远端多一个提交 `eb84875`。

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

从 `eb84875` 导出源码到 `C:\Temp\apriv-ci-eb84875-local\source`，在同一临时目录创建新虚拟环境。以 Python 3.11.9 x64 执行 `python -m pip install ".[test]"`，退出码为 `0`，安装得到 APRIV 0.1.0 和 pytest 9.2.0。随后在 Windows 本机用 PowerShell 执行 workflow 中的测试命令。`C:\Temp` 位于 NTFS 卷上。

| 验证项目 | 实测结果 |
| --- | --- |
| Workflow 静态检查 | `actionlint` 1.7.12 检查通过，退出码 `0` |
| 全量 pytest | 152 个用例。PASS 151，FAIL 0，ERROR 0，SKIP 1。pytest 退出码 `0` |
| JUnit XML | 已生成并解析，152 条用例的计数与 pytest 摘要一致 |
| Action 引用 | 三个发布标签均通过 `git ls-remote` 核对了提交 SHA，所配置的 Action 输入已与对应提交的 `action.yml` 核对 |

`tests/test_fs_adapter.py::test_symlink_and_dangling_link_targets_when_permitted` 因创建符号链接返回 `WinError 1314` 而 SKIP。该结果反映本机账号权限。托管 Runner 的用例计数、符号链接权限及 SKIP 原因待查阅云端详细日志或 XML。

本地验证日志保存于 `C:\Temp\apriv-ci-eb84875-local\install.log`、`pytest.log`、`apriv-pytest.xml` 和 `actionlint.log`。JUnit XML 与 pytest 日志来自最终一次本地命令复跑。

## 首轮 GitHub Actions 运行

2026-12-13 20:49:50（UTC+8），提交 `f713bd6a96f56a00555d36727bf69f8c5e5f4082` 推送至 `main` 后触发 `Windows CI #1`。工作流结论为 `success`，Job `test` 于 20:50:17 完成。检出、配置 Python、安装项目、运行全量 pytest 和上传报告的步骤均显示 `success`。 [运行概要](https://github.com/fulingfufu/apriv/actions/runs/49111621514) · [Job 步骤](https://github.com/fulingfufu/apriv/actions/runs/49111621514/job/151072486430)

运行页列出了 `apriv-pytest-windows`，产物 ID 为 `16674684637`，页面给出的产物摘要为 `sha256:f573ad423cf91dea5e5bf4a549657b7f806d860ec6627649399ed72d72dc8132`。

当前访问未登录。运行概要和步骤状态可查，详细日志与产物下载需要登录。云端用例级 PASS、FAIL、SKIP 计数及原因、Runner 镜像版本、Python 补丁版本和 pytest 实际版本待查看日志或 JUnit XML。当前证据确认的是此次运行的 Job 及其步骤状态。

## 修改文件清单

| 文件 | 变更 |
| --- | --- |
| `.github/workflows/windows-ci.yml` | 新增 Windows 全量测试工作流 |
| `docs/reviews/CI_IMPLEMENTATION_REPORT.md` | 新增实施报告 |

以上为 CI 实施轮的交付文件。工作流已随 `f713bd6` 发布到 `main`，首轮运行记录见上节。

## 后续核验

登录 GitHub 后，从 `Run full test suite` 日志读取云端版本、PASS、FAIL、SKIP 及原因，并与 `apriv-pytest-windows` 中的 JUnit XML 核对。拥有仓库写权限的用户也可在 `Windows CI` 页面使用 **Run workflow** 手动触发。 [GitHub 操作说明](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)

## 核对来源

- GitHub 托管 Runner 标签。 [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- APRIV 工作流文件。 [windows-ci.yml](../../.github/workflows/windows-ci.yml)
- APRIV 的公开运行列表。 [Windows CI](https://github.com/fulingfufu/apriv/actions/workflows/windows-ci.yml)
