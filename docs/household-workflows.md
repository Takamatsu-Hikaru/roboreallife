# 家居流程与主动探索

两道厨房任务使用 `track: household`，在任务包和运行清单按流程记录。上一轮的单次杯子演示属于 `presentation`。已有工业任务继续使用各自的难度字段。

| 家居流程 | 要寻找的线索 | 随后的动作 |
| --- | --- | --- |
| 备茶托盘 `home_pack_drinks_v0` | 岛台任意一侧的便笺夹有一张有色便笺。初始头图看不到其内容，转头检查，必要时检查另一侧。 | 按便笺指定的茶罐顺序，在 1、2、3 号位各摆一罐。 |
| 收拾台面 `home_reset_counter_v0` | 白罐遮住台面的色记。夹起白罐后，头相机可看到原处露出的色记。 | 白罐先归 3 号位，再按色记决定青罐和橙罐在 1、2 号位的顺序。 |

备茶按便笺在左或右、路线按颜色变化交叉得到四种初态。收拾台面的两种初态只换被挡色记，初始物体与底座位姿相同。评分同时看三次真实抬升、各罐归位、接触支撑、松手、直立、连续放稳 0.5 s，以及正确的罐和位置组合是否依序完成。三个阶段与每次放稳事件对齐。

参考策略通过正式观测入口获得头图、腕图和本体反馈，动作路由只读头图。控制段使用已知的固定场景坐标。评测对比配对初态上的最终摆放和实际输入帧，观察线索何时显现。盲选固定路线在本来匹配的路线也会成功，故对照选择另一种路线。当前范围是固定台面的换视角与移开遮挡，房间导航、开柜和跨台面操作属于尚待实测的能力。 [BEHAVIOR-1K 长程任务](https://proceedings.mlr.press/v205/li23a.html) · [HomeRobot 寻找、导航与取放](https://ovmm.github.io/)

## 摩尔复现

在当前项目环境运行。调整源场景后可重建任务和初态。

```bash
python -m scenes.home_kitchen_v0.build
python -m scenes.home_kitchen_v0.workflows
for task in home_pack_drinks_v0 home_reset_counter_v0; do
    python -m tools.freeze_initial_states "tasks/$task"
    python -m rrl run-batch --task "tasks/$task" --subject reference --workers 4 -o "out/${task}_reference"
    python -m rrl run-batch --task "tasks/$task" --subject fixed_route --init-states case_b -o "out/${task}_fixed"
done
python -m tools.home_workflow_review out/home_pack_drinks_v0_reference out/home_reset_counter_v0_reference -o out/review/household
```

`home_workflow_review` 直接从记录的头图解码色记，输出其首次可见的时间和帧，以及抓取和接触时间。任务判定依据物理轨迹，线索帧用于复查参考策略和对照行为。每局最多 65 s、125 次决策。
