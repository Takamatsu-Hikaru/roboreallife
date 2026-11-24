# S1b 药店取药

[仿真任务包](../tasks/pharmacy_pick_v0/task.yaml)把北京海王星辰丹棱街店的取药部署拆成一盒药的取放。目标是暄栖笺牌星苓胶囊 0.25 g，同层陈列同品牌 0.50 g。每局固定题面、目标身份和判分。初态改变五种包装所在槽位和朝向。预算暂定 120 仿真秒、60 次决策。S1c 的参考解跑完 20 个初态后，再确定预算倍数和发布状态。

## 从源码复跑

在仓库根目录用 PowerShell 运行。节点用已有的 env312 和 lavapipe，输出写入本次运行的独立目录。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
& ./tools/moore.ps1 'python -m pytest -q'
& ./tools/moore.ps1 'python -m rrl run --task tasks/pharmacy_pick_v0 --subject noop --init-state shelf_01 --repeat 0 -o $RRL_ROOT/runs/s1b-$(date +%s)'
```

每个决策保存两张无损 RGB 和当时的相机标定。用 `python -m rrl judge <trace.jsonl>` 可从原始轨迹重判。第 0 步的构造轨迹沿用原任务 ID 和 0.1.0 版本，重判时传 `--task tests/fixtures/tasks/pharmacy_fixture_v0`。

## 文件与职责

| 路径 | 用途 |
|---|---|
| [assets/build](../assets/build)、[assets/pharmacy](../assets/pharmacy) | 生成和保存带六面 UV 的药盒、货架、篮子与店铺环境。每个目录中的元数据记录尺寸、惯用材料的工程估重、摩擦与源文件校验和。 |
| [地面原材](../assets/third_party/terrazzo_tiles/source.yaml) | Poly Haven 的 CC0 水磨石纹理。保存原始下载、许可、逐图哈希及精修说明。 |
| [素材工具](../rrl/assets) | 装配共享网格及材质，分开检查可见尺寸、碰撞尺寸、质量与自由下落后的速度、穿入量和抖动。 |
| [场景生成器](../scenes/pharmacy_v0/build.py)、[场景配置](../scenes/pharmacy_v0/layout.yaml) | 三联四层货架、购物篮小车、工作终端和顶灯。配置给出准备关节角、槽位、物体表、判定区域及验收位姿。 |
| [场景装配](../rrl/sim/scene.py)、[复位](../rrl/sim/env.py) | 装入外部机器人和店铺 MJCF。用每个初态独立的 `{id}:layout` 随机流排列包装并施加 ±5° 偏航，固化哈希前让物体自由落稳。 |
| [任务加载](../rrl/task/__init__.py)、[冻结初态工具](../tools/freeze_initial_states.py) | 仿真与离线裁判共读一份物体和区域定义。`python -m tools.freeze_initial_states tasks/pharmacy_pick_v0` 同步更新完整积分状态和题包中的预期哈希。 |
| [渲染器](../rrl/sim/render.py) | 默认 Filament/Vulkan。任务的 `scene.render_backend: osmesa` 可选经典后端。头相机 640×480，右腕 320×240。两条渲染路径共用模型相机、实时外参和像素内参。 |
| [审看图工具](../tools/pharmacy_review.py)、[交付图](../out/S1b/review) | 从真实复位后的相机图取样，放大目标区域，保存总览与测时。局部图保留输入像素。 |
| [整局验收](../tests/test_pharmacy_task.py) | 在两个独立进程复位全部 20 局，核对每个物体的支撑与开局条件。另将目标药盒实物落进篮中校准判分几何，并通过命令行执行、重判和检查完整 noop 图像。 |
| [可达性验收](../tests/test_pharmacy_reach.py) | 对前排每槽的正向及两端偏航求解水平预抓、抓取位姿，复核实际 TCP 和场景接触，另查购物篮上方的松手点。 |
| [素材回归](../tests/test_pharmacy_assets.py)、[传感器回归](../tests/test_sim_sensors.py) | 从模型重跑落稳试验，核对入库素材、缩略图与哈希。交替切换头腕相机，比较同一状态多次取得的全部像素。 |

药店 Filament 使用两倍边长内部采样，滤波缩回任务声明的尺寸，改善远处的小字和层板边缘。关闭随帧变化的后处理，并按固定 sRGB 曲线输出。以下命令在节点重新生成审看图并测量两路相机的帧耗时。

```powershell
& ./tools/moore.ps1 'python -m tools.pharmacy_review --out $RRL_ROOT/runs/s1b-review-$(date +%s)'
```

旧桌面 smoke 场景继续使用原初态与判分，头、腕图像也采用新版尺寸。第 0 步读者可从[归档夹具](../tests/fixtures/tasks/pharmacy_fixture_v0)重放构造轨迹。

## 审看证据

三个头部视角取自 `shelf_01`（画面左）、`shelf_04`（中）和 `shelf_02`（右）。在中槽，整盒占 100×77 个原始像素。局部图对这个矩形作五倍最近邻放大。三节货架共摆放 166 个可动药盒，裁判同时跟踪购物篮。可达性实测的最大位置误差为 0.294 mm，最大朝向误差为 0.001156 rad。[总览](../out/S1b/review/overview.png) · [目标局部](../out/S1b/review/target-crop-5x.png) · [12 种包装](../out/S1b/review/cartons.png)

在 mt-node 上，每个后端预热后交替渲染两路相机各五次。头部、右腕的中位帧时分别为 Filament 272.12、200.31 ms，OSMesa 153.10、164.87 ms。Filament 在这个场景中使用 2× 内部采样和两盏投影灯。每张图在各自后端内重复取样均逐像素一致。另用两个独立进程生成整套场景审看图，五张 PNG 逐字节相同。[逐帧数据与裁剪坐标](../out/S1b/review/render.json)

最终 noop 用尽 60 次决策。原始轨迹保留了 1.20 仿真秒内的 61 个物理帧和 120 张相机图像。[原轨迹](../out/S1b/acceptance/pharmacy_pick_v0__noop__joint_position__shelf_01__r0/trace.jsonl) · [离线判分](../out/S1b/acceptance/noop-verdict.json) · [摩尔测试原文](../out/S1b/acceptance/pytest.log)
