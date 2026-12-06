# 安装与恢复

适用版本 `v1.0.0-preview.1`（`LIMITED_VALIDATION_PREVIEW`）。安装包为 `Industrial-AI-Toolkit-v1.0.0-preview.1-windows.zip`。解压前核对与 ZIP 同时提供的 `SHA256SUMS.txt`。

用已校验的安装 ZIP 或 Git 导出的快照作为部署来源。从 Git 工作树导出可用 `git archive --format=zip --output <新的ZIP路径> HEAD`，再解压到新目录。选择源目录之外的安装根。以下步骤以解包目录为当前工作目录。

1. 安装获授权的 x64 CPython 3.12。版本记录为 3.12.10。若无 `py`，可在当前进程设置 `TOOLKIT_PYTHON` 指定解释器。购买或安装商业软件由用户负责。
2. 运行 `verify.ps1` 核验逐文件 SHA-256。随包 manifests/files.json 用于校验安装载荷。使用 `install.ps1 --home <目录>`，重复运行返回 UNCHANGED。需 NX 时加 `--require-nx`。先运行 `doctor.ps1 --probe-dir <新的ASCII目录>`，自建方块只抽验建模许可。原生 CAM 等应用许可由各回归证明。
3. 运行 `toolkit.ps1 config --output <local.json>`。按需填写 `nx_home`、`vtk_python`、`mcp_python`、`api_index` 的绝对本地路径。`doctor.ps1 --config <local.json>` 可核对版本、缺失依赖和索引状态。NX 可从常见 D/C 盘安装位置及 NX_HOME 或 UGII_BASE_DIR 自动发现。
4. 运行 `toolkit.ps1 module enable <模块> --home <目录>` 或用 disable 停用。管理 NX、MCP 和 VTK 的依赖参见下文。传 `--home` 时以该安装的模块状态执行。
5. `toolkit.ps1 register --project <工作区>` 安装项目级发现 Skill。加 `--mcp --home <目录> --config <local.json>` 同步创建项目级 stdio 注册。已有不同内容时安全退出，由用户把需用条目合并进项目文件。对已信任的项目新开 Codex 对话。安装目录固定用途的外部配置由用户独立存放。
6. `update.ps1 --home <目录> --source <新候选路径>` 会先验包和暂存副本，再切换指针。`toolkit.ps1 rollback --home <目录>` 交换当前和上一次状态。`uninstall.ps1 --home <目录>` 解除活动入口，保留可回滚的版本缓存。项目级注册是独立工作区文件，按项目管理。诊断的事件日志为安装根 events.jsonl，记录时间、动作及内容指纹。NX 原生运行诊断留在私有工作目录。
7. `backup.ps1 --home <目录> --archive <新ZIP>` 备份安装指针、模块及至多两份版本。`restore.ps1 --home <新目录> --archive <ZIP>` 在完整校验后提交目录。更换电脑请安装合法前置依赖，重生成账号和路径配置，运行 doctor、verify 及合成样件，再恢复已获授权的私人数据。个人历史包有单列的外层指纹和内部清单。

## 可选依赖

- **VTK**。新建专用 venv。使用官方 PyPI 轮包或事先取得的本地 wheelhouse，以 `python -m pip install --require-hashes --only-binary=:all: --no-deps -r manifests/requirements-vtk.lock` 装入，并把该环境的 Python 配入模板。此依赖集用于几何子集。VTK 渲染依赖另行准备。
- **NX Open MCP**。新建专用 x64 CPython 3.12 venv。用该环境的 Python 执行 `-m pip install --require-hashes --only-binary=:all: --no-deps -r manifests/requirements-mcp.lock`，再执行 `-m pip install --no-index --no-build-isolation --no-deps integrations/nxopen-mcp` 和 `-m pip check`。有轮包存档时可为第一条命令添加 `--no-index --find-links <wheelhouse>`。使用该 venv 的 Python 执行 `integrations/rebuild_exact_index.py --managed-docs <本地NXOpen XML目录> --output <新DB>`，需包含继承链时加 `--inheritance`。配置索引和解释器后注册。禁用受管模块或卸载后，新启动的项目 MCP 会读取受管状态并退出。已开启的会话需结束后重开。
- **NX12**。内置 Python 保持 3.6.1。NX journal 与原生输入放入新 ASCII 工作目录。候选管理入口支持中文和空格。NX12 的历史 ANSI 路径行为在原生层保留单独限制。

