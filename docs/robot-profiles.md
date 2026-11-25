# 机器人模型接入

任务的 `scene.robot` 指向 `assets/robots/<型号>/robot.yaml`。场景 MJCF 放家具、操纵物和观察机位，机器人描述指定基座、动作关节、TCP、末端夹爪和机器人相机。MuJoCo 从摩尔节点的 `$RRL_ROOT/third_party/` 读机器人 MJCF 和网格，并与场景组合。银河通用 One Golf 固定底座是现有参考模型。 [银河通用配置](../assets/robots/galbot_one_golf/robot.yaml)

| 机型 | 官方输入 | 摩尔接入路径 |
| --- | --- | --- |
| 星海图 Galaxea R1 Lite | 官方 `r1lite_description` 区分轮式双臂平台的多个版本，发行文件以实际 A1 系列手臂和夹爪组合为准。[官方模型及说明](https://github.com/userguide-galaxea/robot_descriptions) | 选定型号和末端，展开 URDF 的网格路径并导出保留机械臂碰撞的 MJCF。首版固定底盘，在 profile 中填写双手 TCP、夹爪行程和挂载相机。发布网格前确认对应版本授权。 |
| AgileX PiPER-X | 官方提供独立的 `piper_x_description.urdf` 和 `piper_x_with_gripper_description.xacro`。单臂六轴，资源仓为 MIT。[官方模型](https://github.com/agilexrobotics/agx_arm_urdf/blob/main/README_EN.md) · [产品页](https://global.agilex.ai/products/piper-x) | 选普通夹爪构型，展开 Xacro 与 `package://` 路径，将 DAE 转成 MuJoCo 支持的可见网格，保留 STL 碰撞。输出一个单臂 profile，并在桌面任务上重新标定机座和腕相机。 |
| Unitree G1 | 宇树发布多个 G1 关节与手部变体。Menagerie 的 `g1_with_hands.xml` 提供 BSD-3-Clause 的 MJCF。[宇树模型索引](https://github.com/unitreerobotics/unitree_rl_gym/tree/main/resources/robots/g1_description) · [Menagerie 模型与许可](https://github.com/google-deepmind/mujoco_menagerie/blob/main/unitree_g1/README.md) | 双足站立用全身平衡控制。固定工位若用简化固定底座，需要明确实际末端和抓取判定。多指手需要单独的闭合动作与接触判定。 |

## 在摩尔检查接口

```powershell
& ./tools/moore.ps1 -Node mt-node -Workspace repo-robot-profile 'python -m tools.robot_profile --task tasks/home_kitchen_demo_v0'
```

在节点上，先用 `--model` 查看某个可被 MuJoCo 编译的模型，再用 `--profile` 检查已填写的 YAML。最后用 `--task` 通过正式场景入口编译组合模型和任务相机。

```bash
python -m tools.robot_profile --model "$RRL_ROOT/repo-codex-robot-intake/unitree_g1/g1_with_hands.xml"
python -m tools.robot_profile --profile assets/robots/galbot_one_golf/robot.yaml
python -m tools.robot_profile --task tasks/home_kitchen_demo_v0
```

每条臂映射一组标量位置关节、顺序相同的初始角及 TCP，TCP 必须在这些关节的后代链上。夹爪填写一条位置执行器、开合两端和两个独立的接触体组。相机填写父 link、局部位置、图像右轴和上轴以及垂直视场角。任务按需要声明头部和一个或两个腕部相机。位置命令沿模型的基座坐标系输入，双臂场景需要各自的可达姿态。用现有 profile 里的 `mjcf` 和归档标识记录实际采用的模型文件。

## 已验证的入口

- 在 `mt-node` 通过居家厨房任务的正式场景入口，银河通用双臂的关节、TCP、夹爪和 `head`、`right_wrist` 相机映射通过预检。
- 同节点已编译 Menagerie 的 Unitree G1 带手模型。模型有 43 条直接位置执行器、一个浮动基座。相机需另行挂载。模型包和 `unitree_g1_model.json` 在 `$RRL_ROOT/repo-codex-robot-intake/`。本轮确认模型加载和接口盘点。 [本次使用的 Menagerie 源版本](https://github.com/google-deepmind/mujoco_menagerie/tree/98a70c569c4c1b6da467a20012f766ee1f8dc521/unitree_g1)
- 星海图 R1 Lite 和 PiPER-X 的官方文件与导入路线已定位。后续需按实机版本导出模型、标定相机和 TCP，再用桌面 demo 验证夹取。
