# 已知限制 / Known limitations

| 能力 / Capability | 验收边界 / Evidence and limits |
| --- | --- |
| 阶段 7、7.5、8、9、10 / Stages 7, 7.5, 8, 9 and 10 | LIMITED |
| 阶段 8 A 项装夹碰撞 / Stage 8 A fixture collision | FAIL |
| 开放网格可信体积 / Trusted volume of open meshes | UNKNOWN |
| 实际径向吃刀宽度、完整注塑模具功能 / Actual radial engagement and complete injection-mold functions | NOT_VERIFIED |
| 刀柄、夹具与连续运动碰撞 / Holder, fixture and continuous-motion collision checking | LIMITED |
| 完整整机动态仿真、实际控制器执行 / Full-machine dynamic simulation and real controller execution | NOT_VERIFIED |
| 干净 Windows、第二台电脑部署 / Clean Windows and cross-computer deployment | NOT_VERIFIED |
| NX12 原生中文及空格工作路径 / Native NX12 work paths with Chinese characters or spaces | LIMITED. 原生操作使用短 ASCII 路径和已授权 NX 模块 / Use short ASCII native working paths and licensed NX modules. |
| NX Agent 原第三阶段正式验收 / NX Agent original phase 3 acceptance | PENDING. 冻结版本 / Frozen tag `v0.4.0-rc.1`. |
| 历史资产完整性 / Historical asset integrity | LIMITED |
| 实际工业生产就绪 / Industrial production readiness | NOT_VERIFIED |

离线 NC 样件仅用于教学。VTK 锁定环境用于无渲染几何核查。历史宿主为 Windows x64、CPython 3.12.10 和 NX 12.0.0.27。更换运行环境后应重做相关验证。

Offline NC samples are teaching inputs. The pinned VTK environment covers headless geometry checks. The historical host used Windows x64, CPython 3.12.10 and NX 12.0.0.27. Rerun the relevant checks after changing environments.
