# 机器人模型接入

任务的 `scene.robot` 指向 `assets/robots/<型号>/robot.yaml`。场景 MJCF 放家具、操纵物和观察机位，机器人描述指定基座、动作关节、TCP、末端夹爪和机器人相机。MuJoCo 从摩尔节点的 `$RRL_ROOT/third_party/` 读机器人 MJCF 和网格，并与场景组合。银河通用 One Golf 固定底座是现有参考模型。 [银河通用配置](../assets/robots/galbot_one_golf/robot.yaml)

| 机型 | 官方输入 | 摩尔接入路径 |
| --- | --- | --- |
| 星海图 Galaxea R1 Lite | 官方 GalaxeaManipSim 的双 A1X、G1 夹爪和三相机构型。 | 固定底盘与躯干，保留关节、夹爪和相机链。[准备与验收](../assets/robots/galaxea_r1_lite/README.md) |
| AgileX PiPER-X | 官方独立六轴 PiPER-X 和 AGX 平行夹爪。 | 固定底座保留关节与碰撞网格，挂载工作台和右腕相机。[转换与验收](../assets/robots/piper_x/README.md) |
| Unitree G1 | Menagerie 的带手 G1 MJCF。 | 派生固定骨盆工位，保留原 43 条位置执行器与手部运动链。[工位与验收](unitree-g1-workcell.md) |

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
- R1 Lite 右臂在 3.44 s 完成双侧夹爪接触夹取，方块最高抬升 73.1 mm。左臂夹取、移动底盘和活动躯干尚待实测。
- PiPER-X 在 6.06 s 完成夹起、搬运、放置和松夹，试块最高抬升 81.31 mm、横移 140.22 mm。
- G1 固定工位实测右腕关节位置控制和开掌推盒。盒子向前移动约 102 mm，3.34 s 在目标区通过。多指抓取和自由站立尚待实测。
