# AgileX PiPER-X

此 profile 接入固定底座的六轴 PiPER-X 与官方 AGX 平行夹爪。夹爪保留两个实体滑动关节，由一个位置执行器驱动，再用 MuJoCo 等式约束同步另一侧。TCP 位于夹爪中心线，距夹爪基座 128 mm。工作台相机固定在基座坐标系中，腕部相机随夹爪运动。

模型源使用 AgileX 官方 MIT 版本。转换保留 URDF 关节轴、关节限位、刚体质量、惯量、STL 碰撞网格和 DAE 材质颜色。碰撞引擎使用 STL 网格的凸包。作为同一个轴承组件装配的基座和转台在官方碰撞网格中相交，此安装排除了该相邻碰撞对。伺服增益、夹爪摩擦与相机参数用于仿真接入。 [官方模型版本](https://github.com/agilexrobotics/agx_arm_urdf/tree/680fa925cd00db7e2628563d2edc5540963045de)

## 安装与运行

在自有工作目录下载输入，输出到仿真数据根目录。转换脚本仅用 Python 标准库。

```bash
git clone --filter=blob:none --sparse https://github.com/agilexrobotics/agx_arm_urdf.git
git -C agx_arm_urdf sparse-checkout set piper_x agx_gripper
git -C agx_arm_urdf checkout 680fa925cd00db7e2628563d2edc5540963045de
python assets/robots/piper_x/prepare.py agx_arm_urdf "$RRL_ROOT/third_party/agilex_piper_x"
python -m tools.robot_profile --profile assets/robots/piper_x/robot.yaml
python -m tools.piper_x_smoke -o out/piper_x_smoke
```

桌面 smoke 生成一个草稿任务，走正常任务入口挂载机器人、冻结并恢复初态、渲染工作台和腕部相机。参考策略使用 RRL 末端位置控制夹起试块并放到接收垫。报告、原始轨迹和相机图保存在输出目录中。

## 摩尔验收

`mt-node` 的 MuJoCo 4.0.1 / Filament 工作台回合通过。夹爪两侧同时接触试块的记录帧有 192 张，最高抬升 81.31 mm，横移 140.22 mm。试块落在接收垫上，松夹后保持稳定 0.30 s。裁判在仿真时间 6.06 s 确认六个条件全部通过。

证据目录为 `$RRL_ROOT/repo-codex-rrl-piper-x/out/piper_x_fourth/`，包含 `report.json`、双视角原始图像和逐帧轨迹。
