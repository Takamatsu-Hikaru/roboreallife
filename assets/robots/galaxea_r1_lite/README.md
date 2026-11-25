# 星海图 Galaxea R1 Lite · 固定工位

采用 GalaxeaManipSim 的官方 R1 Lite 仿真构型，包含两条 A1X 六轴机械臂和两个 G1 平行夹爪。模型包保留官方仿真碰撞体和关节限位。底盘及躯干锁定在源模型的零位。每个夹爪由一条位置伺服驱动，两条直线轴通过反向等式约束同步。TCP 取官方两侧夹持面的中心。头部与双腕沿用官方仿真相机挂载位置和垂直视场角。[源模型](https://github.com/OpenGalaxea/GalaxeaManipSim/tree/abe7f5161eeaa150e6eaffdf443af5df7f23f356/galaxea_sim/assets/r1_lite) · [硬件说明](https://docs.galaxea-ai.com/Guide/R1Lite/R1Lite_Hardware_Introduction/)

源版本为 `abe7f5161eeaa150e6eaffdf443af5df7f23f356`。下载目录保留该版本的 Apache-2.0 LICENSE 和 NOTICE，后者载有派生部分的 MIT 署名。构建选择源仿真包内的 STL 外形，自定义 MJCF 颜色、固定工位的电机阻尼和夹爪伺服。夹爪的关闭端按仿真碰撞盒的实际间距设置。[LICENSE](https://github.com/OpenGalaxea/GalaxeaManipSim/blob/abe7f5161eeaa150e6eaffdf443af5df7f23f356/LICENSE) · [NOTICE](https://github.com/OpenGalaxea/GalaxeaManipSim/blob/abe7f5161eeaa150e6eaffdf443af5df7f23f356/NOTICE)

```bash
python assets/robots/galaxea_r1_lite/build.py "$RRL_ROOT/third_party/galaxea_r1_lite_abe7f516" --fetch
python -m tools.robot_profile --task tasks/galaxea_r1_lite_smoke_v0
python -m tools.verify_states tasks/galaxea_r1_lite_smoke_v0
python -m rrl run-batch --task tasks/galaxea_r1_lite_smoke_v0 --subject reference --workers 1 -o out/r1lite-smoke/reference
python -m rrl run-batch --task tasks/galaxea_r1_lite_smoke_v0 --subject noop --workers 1 -o out/r1lite-smoke/noop
python -m tools.panorama tasks/galaxea_r1_lite_smoke_v0 -o out/r1lite-smoke/panorama
```

`build.py --fetch` 可在能访问 GitHub 的机器运行，再将完整下载目录同步到摩尔的 `$RRL_ROOT/third_party/galaxea_r1_lite_abe7f516`。源码、网格、转换模型和许可证均放在这个外部目录。构建输出的源文件清单摘要对应 `robot.yaml` 的 `archive_sha256`。

在 `mt-node` 的 `repo-codex-r1lite-intake` 中，正式场景入口通过双臂、双夹爪和三相机检查。冻结初态 1/1 复现。右手参考解在 3.44 秒通过，方块最高抬升 73.1 mm，右手两侧夹爪从 1.848 秒起保持接触至结束，持续 1.592 秒。空操作未抬起或夹住方块，两个判定条件均失败。初态与抬起时的头腕图和接触数据位于节点工作区的 `out/r1lite-smoke/`。当前任务覆盖固定工位右手夹取，左臂夹取、移动底盘与躯干控制尚未实测。
