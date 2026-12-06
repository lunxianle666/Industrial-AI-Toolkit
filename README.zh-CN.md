# Industrial AI Toolkit v1.0.0-preview.1

[English](README.md)

面向工业 CAD、CAM、模具设计及工程工作流的开放式、模块化、可扩展 AI 自动化工具体系。

本预览版的发行级别为 `LIMITED_VALIDATION_PREVIEW`。Windows 核心提供部署与离线教学检查。可选模块提供 VTK 网格核查、基于合法本机文档的 NX Open API 精确检索和已授权 NX 12 环境下的 journal 执行。

## 快速开始

使用 x64 CPython 3.12。先比对安装 ZIP 随附的 SHA-256，再解压到新目录。从解包目录运行以下命令。

```powershell
.\verify.ps1
.\install.ps1 --home 'C:\Toolkit Lab'
.\doctor.ps1 --home 'C:\Toolkit Lab' --no-auto-nx
.\toolkit.ps1 discover --home 'C:\Toolkit Lab'
.\toolkit.ps1 nc-check --home 'C:\Toolkit Lab' --input .\examples\OFFLINE_SYNTHETIC_INPUT.nc.txt
```

NC 样件仅供离线教学，预期结果为 LIMITED。参阅[安装与恢复](docs/deployment.md)及[教学示例](examples/README.md)。

[发行说明](docs/release-notes.zh-CN.md)记录阶段 8 的教学实测和 RC1 部署证据。[能力说明](docs/capabilities.md)与[已知限制](docs/known-limitations.md)列出验收范围。实际工业生产就绪为 **NOT_VERIFIED**。

第一方内容采用 Apache-2.0。参阅[版权声明](NOTICE)。参阅[许可范围](docs/licenses.md)及[第三方公告](THIRD_PARTY_NOTICES.md)。
