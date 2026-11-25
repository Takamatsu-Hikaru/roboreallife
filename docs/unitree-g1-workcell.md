# Unitree G1 固定工位演示

使用 Menagerie 的 BSD-3-Clause G1 模型，包含 29 轴本体和两只七轴手，来源版本为 `98a70c5`。工位派生模型固定骨盆，保留原模型的 43 条位置执行器、手部运动链和碰撞几何。左右手补 TCP，任务启用躯干上的头部相机和右腕相机。本轮操作用开掌推盒，盒子是有质量、摩擦和自由关节的刚体。配置中的夹爪通道可驱动食指近端的一条关节。 [原始模型说明](https://github.com/google-deepmind/mujoco_menagerie/blob/main/unitree_g1/README.md) · [宇树 G1 本体](https://www.unitree.com/g1/)

## 摩尔验证

- `mt-node` 上，同一任务入口通过双臂关节、TCP、末端通道与两路相机映射检查。冻结的单个初态可复现。
- 直接位置命令将右腕偏航从 0.0497 rad 驱动至 0.2101 rad，目标 0.220 rad，0.6 s 内完成，控制器未限幅。
- 参考解以四段笛卡尔动作推动零件盒，盒子沿 X 移动约 102 mm 并完全进入目标区。盒子在桌面上保持直立，伴随平面偏航，连续稳定 0.4 s 后于模拟时间 3.34 s 通过所有四条判定。空操作对照未进入目标区。
- 观察机位视频由同一条成功轨迹重放，重放的终态物体位置和四元数与原记录一致。聚焦范围是固定工位的关节运动与开掌推盒。

## 复现

Moore 数据目录已经保留模型包和许可。更换节点数据目录时，将 [固定版本的模型目录](https://github.com/google-deepmind/mujoco_menagerie/tree/98a70c569c4c1b6da467a20012f766ee1f8dc521/unitree_g1) 放到可访问路径，向准备脚本传入 `--source <路径>`。

```bash
python -m tools.prepare_unitree_g1
python -m tools.robot_profile --task tasks/unitree_g1_workcell_v0
python -m tools.verify_states tasks/unitree_g1_workcell_v0
python -m rrl run --task tasks/unitree_g1_workcell_v0 --subject reference --init-state workcell_01 --repeat 0 -o "$RRL_ROOT/runs/unitree-g1-workcell"
trace=$(find "$RRL_ROOT/runs/unitree-g1-workcell" -name trace.jsonl -print -quit)
python -m tools.robot_workcell_film tasks/unitree_g1_workcell_v0 "$trace" --camera review_worktop -o out/review/unitree-g1/frames
```

本轮轨迹在 `$RRL_ROOT/runs/unitree-workcell-final-02/`。本地回传的逐局轨迹、评分、关节观测和相机图在 `out/review/unitree-g1/`。
