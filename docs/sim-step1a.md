# S1a 仿真层阅读与复跑

在仓库根目录运行。下面的第一条命令保存一局轨迹、考生收到的 PNG 和离线判分结果（标准输出）。第二条对任务包的两个初态各跑一次，在输出目录生成 `report.md` 和 `report.json`。每次用新的输出目录，便于保留同一局的旧证据。`tools/moore.ps1` 每次会重新同步源码；示例把结果写在节点持久目录 `$RRL_ROOT/runs/`。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
powershell -NoProfile -ExecutionPolicy Bypass -File tools/moore.ps1 'python -m rrl run --task tasks/smoke_pick_v0 --subject declare_done --init-state table_a --repeat 0 -o $RRL_ROOT/runs/s1a-single'
powershell -NoProfile -ExecutionPolicy Bypass -File tools/moore.ps1 'python -m rrl run-batch --task tasks/smoke_pick_v0 --subject joint_wave --repeats 1 -o $RRL_ROOT/runs/s1a-wave'
powershell -NoProfile -ExecutionPolicy Bypass -File tools/moore.ps1 'python -m pytest -q'
```

## 从初态到判分

1. 从 [任务包](../tasks/smoke_pick_v0/task.yaml) 读题面、几何与预算。从 [机器人描述](../assets/robots/galbot_one_golf/robot.yaml) 定位官方固定基座模型。[scene.py](../rrl/sim/scene.py) 通过 MjSpec 组合模型、[桌面片段](../scenes/smoke_table.xml) 和两路相机。机器人模型留在节点的 `$RRL_ROOT/third_party/`。
2. [env.py](../rrl/sim/env.py) 的 `generate_manifest(task_dir)` 固化两个初态。它按初态 ID 的 `layout` 流在桌面上抽取位置偏移，保存完整积分状态、自由物体位姿和从该状态落稳后得到的 SHA-256。日常运行直接读 [初态清单](../tasks/smoke_pick_v0/init_states.json)。每次复位恢复控制量和求解器状态，推进 250 个 2 ms 物理步，将计时归零，再与清单和任务包里的摘要核对。
3. [runner.py](../rrl/runner.py) 在仿真暂停时生成观测并调用 `Subject.act`。图像按相机名索引；本体状态含关节角和夹爪闭合比例；`spec` 提供控制方式、控制周期、限位、双臂、实时相机标定和预算。用量由适配器逐次填入 `subject.usage`，脚本用 `null` 表示缺价。普通考生只收到这些数据、题面、仿真时间、上次动作反馈和独立的采样随机流。内部 [脚本](../rrl/subjects/scripted.py) 可读取绑定的环境，并在轨迹里标记特权。
4. [control.py](../rrl/sim/control.py) 检查时长和限位。每 20 ms 是一个控制周期。在整个动作时长内，关节参考角从实测角度线性插值到目标，伺服在原有力矩和控制范围内补偿重力与速度偏置。夹爪直接接收映射后的开合目标。末端控制使用基座坐标系和阻尼最小二乘逆解。不可达目标拒绝执行，下一次观测给出 `feedback.error`。越限目标在 `feedback.clipped` 中列出。
5. [recorder.py](../rrl/sim/recorder.py) 在每个物理步检查接触，按与本任务控制周期一致的 50 Hz 采样。夹持、物体接触和支撑接触变化立即补帧。决策前保存原图和观测快照。执行器将记录前缀交给同一个第 0 步裁判，确认成功的那一帧即可中断动作。收到 `done` 后保持最后指令，最多再等 0.5 仿真秒。推理单独记录单调墙钟，不推进仿真。
6. [render.py](../rrl/sim/render.py) 实现 OSMesa 快档。`intrinsics` 为像素内参矩阵。`camera_to_mount`、`camera_to_world` 为从相机光学系出发的 4×4 变换，光学系 x 向右、y 向下、z 向前。相机随头或腕移动，每次观测重新计算外参。

这道草案用红盒顶部白色 A 字指定目标。镜像弯肘让双手收至身前，头部俯视桌面，右腕从近处看手指和接近方向。头图 320×240，腕图 160×120。三种内置考生分别叫 `noop`、`declare_done`、`joint_wave`。完整取放参考解在 S1c 实现。

## 动作示例

| 赛道 | 传给执行器的 JSON |
|---|---|
| 关节角，rad | `{"joints":{"right_arm_joint4":2.2},"grippers":{"right":0.5},"duration_s":0.4}` |
| 末端位置，m | `{"arm":"right","position":[0.42,-0.46,0.82],"grippers":{"right":0},"duration_s":0.4}` |
| 末端位置，双手同时，m | `{"arms":{"left":{"position":[0.42,0.20,0.95]},"right":{"position":[0.42,-0.20,0.95]}},"grippers":{"left":1,"right":1},"duration_s":1.0}` |
| 末端赛道只动夹爪 | `{"grippers":{"right":1},"duration_s":0.4}` |
| 两种赛道均可宣布完成 | `{"done":true}` |

末端赛道的动作还可以带 `joints`，只能给头和腰（`head_joint1/2`、`leg_joint1–5`）关节角，例如 `{"joints":{"leg_joint4":-1.5},"arm":"right","position":[...],"duration_s":1.5}`；手的目标按身体到达命令姿态后求解。腰这类大关节的舵机跟随有滞后（约等于转速 × 0.1 秒），转身后需要停顿片刻才完全到位。一个动作里没写的身体关节，求手的逆解时按它当时的实际角度算（不是上一次的命令值），所以腰还没转到位就下手部目标，手会偏一点。逆解先从当前姿态出发求解；不收敛时，再在当前姿态上延长迭代、从当前姿态附近的扰动姿态和 5 个随机姿态出发，所有解里取离当前姿态最近的一个（以前取第一个随机重启的解，4 cm 的小位移也可能换肘部构型，手臂甩过 1.8 m 高）；仍都失败时再从机器人就绪姿态、场景初始姿态和更多随机姿态出发，同样取最近的解。离当前姿态很远的解会让手臂大幅摆动。双手写法里每只手各自求逆解，所有关节共用同一个插值时钟，两只手同时出发、同时到达；任何一只手够不着，整条动作都拒绝。单手写法 `arm/position/quat` 和双手写法 `arms` 不能混用。省略的关节和夹爪保持此前的控制指令。末端动作可加基座系四元数 `quat`，顺序为 wxyz；省略时保持当下 TCP 朝向。夹爪 0 表示张开，1 表示合拢。通过 Python 接入时继承 [Subject](../rrl/subjects/__init__.py)，设置 `name`、`control_mode` 并实现 `act`，再调用 `run_episode(task_dir, subject, init_state, repeat, out_dir)`。
