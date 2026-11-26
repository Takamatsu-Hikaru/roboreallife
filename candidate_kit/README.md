# 考生接口：三路图像进，操作指令出

考生交一个目录（下称"程序"），里面有 `program.yaml` 和入口脚本。评测时，runner 在单独的进程里启动它：每个控制决策把一次观测发过去，程序回一个动作。程序拿不到仿真器、任务包、判定条件和参考解，只拿到下面列出的观测。

```yaml
# program.yaml
entry: program.py           # 以 `python -E -s program.py` 在本目录内启动，本目录里的其他模块可以直接 import
control_mode: ee_position   # 或 joint_position，须在任务允许的控制方式内
act_timeout_s: 120          # 每次决策的墙钟上限；思考时仿真暂停
```

跑一局：`python -m rrl run-batch --task tasks/<题> --subject program:<程序目录> --init-states <初态> -o <输出目录>`。

## 通信

一行一个 JSON。`rrl_client.py` 已经实现，复制到程序目录里用 `run(Policy)` 即可；stdout 只能走协议，日志写 stderr。

| 方向 | 内容 |
|---|---|
| runner → 程序 | `{"type": "reset", "seed": 整数}`，程序回 `{"ready": true}` |
| runner → 程序 | `{"type": "observation", "observation": {...}}`，程序回 `{"action": {...}}` |

## 观测

| 字段 | 内容 |
|---|---|
| `instruction` | 题面，同一道题所有初态相同 |
| `sim_time` | 仿真时间，秒 |
| `images` | `head`、`left_wrist`、`right_wrist` 三路 RGB，H×W×3 uint8（客户端解码后）。头部 640×480，腕部 320×240；以任务声明为准 |
| `proprioception` | `joints`：各受控关节角（rad）；`grippers`：各夹爪开合，0 张开、1 合拢 |
| `spec.cameras.<名>` | `width`、`height`、`intrinsics`（3×3，像素中心从 (0,0) 起）、`camera_to_world`（4×4）、`mount_body`、`camera_to_mount`。相机系 x 向右、y 向下、z 向前。腕部相机随手运动，每次观测给当时的位姿 |
| `spec.base_to_world` | 机器人底座在世界系的位姿（4×4）。末端动作的位置和朝向都在底座系里 |
| `spec` 其余 | `control_mode`、`control_period_s`（动作时长须是它的整数倍）、`joint_limits`、`arms`（各臂关节名和 TCP 名）、`budget` |
| `feedback` | 上一个动作的执行结果：`ok`，失败时 `error`（如 IK 不可达），越限时 `clipped` |

不给物体位姿、物体列表和深度图。世界系 z 向上。

## 动作

格式见 [docs/sim-step1a.md](../docs/sim-step1a.md) 第 2 节：末端位置 `{"arm": "right", "position": [x, y, z], "quat": [w, x, y, z], "grippers": {"right": 0..1}, "duration_s": t}`，双手 `arms`，头和腰用 `joints`，宣布完成 `{"done": true}`。不提供"拿起某物"这类技能。

## 示例

`examples/look/`：转头看两侧，把收到的每路图像和观测字段存到 `look_out/`，然后宣布完成。用来确认三路相机和标定确实到达。
