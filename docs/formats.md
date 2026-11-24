# S0b 离线评测协议与格式

一个任务目录定义题意、几何和评分协议。一份 UTF-8 JSON Lines 保存一局的原始证据。裁判读取两者，报告从逐局结果计算统计量。示例的完整字段和值见 [task.yaml](../tests/fixtures/tasks/pharmacy_fixture_v0/task.yaml)。

## 在仓库根目录跑一遍

使用 Python 3.10 或更高版本。运行包只依赖 PyYAML，测试另用 pytest。以下 PowerShell 命令用已有虚拟环境，在临时目录生成一局参考解和七局错解。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$demo = Join-Path ([IO.Path]::GetTempPath()) ("rrl-s0b-" + [guid]::NewGuid())
.venv/Scripts/python -m rrl validate-task tests/fixtures/tasks/pharmacy_fixture_v0
.venv/Scripts/python -m tests.fixtures.pharmacy "$demo/traces"
.venv/Scripts/python -m rrl judge "$demo/traces/reference.jsonl" --task tests/fixtures/tasks/pharmacy_fixture_v0
.venv/Scripts/python -m rrl judge "$demo/traces/wrong_box.jsonl" --task tests/fixtures/tasks/pharmacy_fixture_v0 --override target=box_b
.venv/Scripts/python -m rrl report "$demo/traces" --task tests/fixtures/tasks/pharmacy_fixture_v0 -o "$demo/report"
.venv/Scripts/python -m tests.fixtures.pharmacy "$demo/subject-b" --subject fixture-b --case idle
.venv/Scripts/python -m rrl report "$demo/subject-b" --task tests/fixtures/tasks/pharmacy_fixture_v0 -o "$demo/report-b"
.venv/Scripts/python -m rrl compare "$demo/report/report.json" "$demo/report-b/report.json"
.venv/Scripts/python -m pytest -q
```

打开 `$demo/report/report.md`，逐局链接指向原始 JSONL。八条不同的构造轨迹中只有参考解成功。它在 0.7 仿真秒开始放稳，1.3 秒的采样帧确认成功。将同一条拿错药轨迹改判为 `box_b` 应成功。两个示例考生的比较可检查配对、未匹配的序号和双侧 p 值。这些确定性配方用于验证裁判和统计量。用 pass^k 解释考生的重复可靠性时，独立重复的随机性来自考生采样或环境扰动。测试图像是一像素的内嵌样图。

## 任务包

任务位于 `tasks/<id>/task.yaml`。字符串使用 UTF-8，版本号和日期建议加引号，示例为 `'0.1.0'` 和 `'2026-11-23'`。几何量以米为单位，时间以秒为单位。世界坐标使用右手系，+Z 朝上，X、Y 为水平轴。静态区域直接使用世界坐标。

| 字段 | 含义和例子 |
|---|---|
| `id`、`version` | 稳定的任务标识和协议版本，例如 `pharmacy_pick_v0`、`'0.1.0'`。更改题面、几何、条件或初态后更新版本，并保留旧任务包供重判。 |
| `draft` | YAML 布尔值。草案允许待核实的文字或方案路径写 `TODO`。正式包的任何字段出现 TODO 都会被拒绝。结构、枚举和数值在两种状态下均检查。 |
| `case_card.source` | 映射。`company` 公司，`product` 产品或项目，`url` 原始材料地址，`date` 发布日期，均为非空字符串。加载器离线检查字段。 |
| `case_card.evidence_level` | `demo` 演示、`pilot` 试点、`deployment` 部署、`scaled` 规模运营。药店草案在 `our_changes` 标出 demo 等级待复核。 |
| `case_card.real_action` | 来源中展示的动作原文或描述。待核实的动作在草案中标 TODO。 |
| `case_card.work_unit` | 一件合格产出的判据，例如“指定药盒完整在篮内，受篮底支撑，已松手，放稳 0.5 秒”。 |
| `case_card.our_changes` | 场景简化、替代测量和自定参数。示例说明了速度和位移阈值的含义。 |
| `scene.ref` | 场景引用字符串，例如 `pharmacy_shelf_fixture_v0`。 |
| `scene.regions.<名>.min / max` | 静态盒的两端，均为 `[x,y,z]`。例如篮底为 `[-0.16,-0.13,0]` 至 `[0.16,0.13,0.02]`。允许厚度为零的平面。区域和物体使用不同名字。 |
| `init_states` | 有序清单。每项可写为 ID 字符串或 `{id: shelf_a, hash: '…'}`，ID 在两种写法间也必须唯一。`hash` 可省略。药店构造器取首帧的 `objects`、排序后的 `holding` 和无向 `contacts`，按键排序，写成紧凑 UTF-8 JSON 再取 SHA-256。引擎接入时两端应使用同一套状态序列化规则。 |
| `instruction` | 考生应收到的完整题面。逐次实收文本另存入轨迹。 |
| `objects[].name / half_extents` | 每个物体的唯一名字和沿物体局部坐标轴的三个正半尺寸。例如 `box_a` 为 `[0.04,0.018,0.02]`。包围盒以物体位姿原点为中心。 |
| `target` | 目标物体名，例如 `box_a`。条件的 `object: '$target'` 在判分时解析到该对象。 |
| `conditions[].name / kind / params` | 局内唯一条件名、下表中的谓词类型、该类型的参数映射。条件名供组合、错解清单和证据索引使用。 |
| `conditions[].basis` | 题面或案例卡一个文字字段里的连续原文，例如“受篮底支撑”。加载器逐条拒绝缺失、空白或找不到原文的依据。原文能否支持该判据还需要审题人判断。 |
| `success.all / hold_s` | 同时必需的条件名列表，以及它们必须连续成立的仿真秒数，例如 `0.5`。列表以外的条件仍会产生诊断。零时长表示单帧达标即可。 |
| `stages`（可选） | 有序的条件名列表。药店示例依次查夹住目标、抬起目标、在篮内或上方松手、整盒入篮。按顺序追踪已观察到的最长前缀，同帧可推进多步，已达步骤保留。放稳时长另由主判据确认。 |
| `control_modes` | 允许的赛道。可选 `ee_position` 末端位置、`joint_position` 关节位置、`continuous` 连续控制。 |
| `budget.max_sim_s / max_decisions / max_cost_usd` | 自首帧起的仿真秒数、实际决策次数、已知美元花费的硬上限。例如 `10 / 20 / 1`，确认成功时恰好等于上限合法。 |
| `reference_solution` | 包内相对路径。S0 也支持 `solutions.yaml#reference`，定位 YAML 中命名的轨迹配方。 |
| `wrong_solutions[].path / expected_failures` | 错解相对路径和预期破坏的必需条件名列表。例如 `solutions.yaml#roll_in` 对应 `[was_carried_into]`。样例测试从包中读取配方，用报告的分项结果核对原因。 |

### 条件库

| kind | params | 在每一帧如何判定 |
|---|---|---|
| `inside_region` | `object, region, margin` | 根据姿态将盒体沿三个世界轴投影。沿每轴的投影都完整落入区域才通过。非负 `margin` 向内收缩六个面，边界包含在内，计算保留 10⁻¹² 米浮点容差。 |
| `supported_by` | `object, surface` | `surface` 为命名静态区域。须与该面有接触，物体中心高于面顶，盒体与支撑面的水平投影重叠。 |
| `not_held` | `object` | 此帧夹爪的 `holding` 列表中没有该对象。初帧也可能成立。 |
| `at_rest` | `object, max_speed` | 世界系线速度的欧氏长度严格小于阈值（米/秒）。 |
| `was_grasped` | `object` | 至少一帧的 `holding` 包含目标，用夹持证据确认取对了物体。 |
| `was_lifted` | `object, min_lift` | 在一次持握中，目标中心比抓取前一帧高至少 `min_lift` 米，默认 0.01 米。若首帧已夹持，以该帧为基准。 |
| `was_carried_into` | `object, region, min_lift` | 在同一次持握中达到抬升门槛，再在篮内或上方松手。`min_lift` 默认 0.01 米。松手帧的中心须落在区域 XY 范围内，Z 不低于底部。重新抓取会重设高度基准，已完成的交付事件保留。 |
| `others_undisturbed` | `max_displacement` | 从初帧到当前帧，每个非目标物体的中心离其初始中心都严格小于阈值（米）。超过或等于阈值后，搬回原处仍留下扰动记录。 |

所有速度和位移阈值都为正。`was_carried_into` 检查放置过程，`inside_region` 检查盒体边界。两者允许不同落点和旋转角。

## 单局 JSON Lines

文件依次包含一行 header、按发生顺序交错的 frame 和 decision、最后一行 end。每行一个 JSON 对象，`type` 为对应的小写类别。数字必须有限，重复的 JSON 键会报错。首个 frame 是首个观测。仿真时钟和单调墙钟各有自己的起点，后者在同一局内以同一计时源计秒。

| header 字段 | 含义和例子 |
|---|---|
| `schema_version` | 文件格式版本。v1 的值是整数 `1`。 |
| `episode_id` | 唯一局号，例如 `shelf_a-run-01`。一份报告中的重复局号会报错。 |
| `task_id / task_version` | 所用任务包标识与版本。裁判核对两者。 |
| `init_state` | 任务包中声明的初态 ID，对应的首帧记录摆放实态。 |
| `init_state_hash` | 本次实际复位状态的摘要。若清单和 header 都提供摘要，裁判逐字比较，失配记 `fault_kind=sim`。缺一方时仍可重判旧轨迹。 |
| `subject.name / type` | 被测系统名和类型。类型为 `harness`、`api`、`policy` 或 `scripted`。内部脚本用 `scripted`，并在 `subject` 中写 `privileged: true`。 |
| `control_mode` | 本局赛道，须获该任务允许。 |
| `clock_rule` | 固定为 `paused_during_inference`。考生收到观测至交回动作期间仿真暂停。 |
| `versions.judge / assets / simulator / rrl` | 本局生成时使用的裁判、素材、引擎、框架版本，均为字符串。构造局可填 `synthetic-v1`。重判另输出实际使用的 `judge_version`。 |
| `repeat_index` | 同一考生、赛道、初态内计划的非负重复序号。不同考生用相同序号做配对。旧轨迹可省略，报告保留其单局计分，并注明无法精确配对。 |
| `attempt` | 同一试次的尝试编号，首跑为 1，旧轨迹缺省为 1。每次重跑沿用 `repeat_index`、将 `attempt` 加 1、换用唯一 `episode_id`。 |

| frame 字段 | 含义和例子 |
|---|---|
| `sim_time / wall_time` | 观测的仿真秒和墙钟秒。各帧仿真时间严格递增，所有记录的墙钟单调。 |
| `index`（可选） | 从 0 连续递增的帧号。一局内统一使用或省略。使用时删去中间样本会触发缺帧错误。裁判返回的帧号总是按 frame 行从 0 计数。 |
| `objects.<名>.pos` | 物体包围盒中心在世界系的位置 `[x,y,z]`，单位米。各帧的物体集合均须匹配任务包。 |
| `objects.<名>.quat` | 从局部坐标转到世界坐标的单位四元数，顺序 **wxyz**。例如 `[1,0,0,0]` 是单位旋转。 |
| `objects.<名>.lin_vel` | 世界系线速度 `[vx,vy,vz]`，单位米/秒。例如 `[0,0,-0.03]`。 |
| `contacts` | 无向接触对列表，例如 `[["box_a","basket_floor"]]`，端点为物体或命名接触面。空列表表示无接触。 |
| `holding` | 当前确实夹住的物体名列表，例如 `["box_a"]` 或 `[]`。这是状态证据，夹爪命令另存于 decision。 |

| decision 字段 | 含义和例子 |
|---|---|
| `index / sim_time` | 从 0 连续递增的决策序号，以及最新观测帧的仿真秒。同一观测上可作多次决策。 |
| `wall_start / wall_end` | 推理开始及结束的墙钟秒，区间按发生顺序排列。差值计入推理用时。 |
| `input.instruction` | 实际交给考生的题面原文。与指定版本的题面不同时，裁判记录决策序号并将本局列入故障。 |
| `input.images` | 考生实际收到的图像引用列表，例如 `["images/0001.png"]`。相对路径以轨迹文件目录为基准，也可用内嵌 data URI。实际发送零张图时如实记录 `[]`。 |
| `action` | 考生输出的原始动作，任意非 null JSON 值。例如 `{"position":[0,0,0.3],"grip":"close"}`。 |
| `subject_done`（可选） | 布尔值。`true` 表示本次决策宣布完成，以该决策的 `sim_time` 为宣布时刻。此后执行器保持最后指令、继续采帧，直到确认成功、触发上限或到达宣布后 `hold_s` 秒的截止帧。 |
| `usage` | 未取得计量时填 `null`。有记录时包含非负整数 `input_tokens / output_tokens`、本次计价后的非负美元金额 `usd`、计价版本字符串 `price_version`。确知免费时可记录 0 美元及相应口径。 |

最后一行例如 `{"type":"end","reason":"success"}`。首次确认成功写 `success`，宣布后等满仍未成功写 `subject_done`。预算终止写 `budget_exhausted`，可附 `limit` 指明任务包中的上限键。故障写 `fault` 并附 `fault_kind`，取 `sim`、`judge`、`infra` 或 `subject_crash`。复位故障可在 header 后直接写故障 end。旧文件只在 end 写 `subject_done` 时，裁判仍判已记录的连续段，宣布和等待的实际时长无法回溯。

Python 接口 `write_trace(path, records)` 接受按记录顺序生成字典的迭代器，父目录须存在。写入完整文件并验证后，原子替换目标。`read_trace(path)` 返回包含 `header / frames / decisions / end` 的 Trace。扩展字段会保留，可按需要记录执行后的动作、关节位置和实发本体观测。旧轨迹能重算哪些新指标，取决于录下了哪些信号及其采样密度。

## 逐帧判分

每项条件返回 `ever`、`first_time`、`evidence_frame` 和 `at_end`。必需条件同时为真的首帧开始计时，任一条件为假就重新计时。到第一个已持续满 `hold_s` 的采样帧，若仍在预算和宣布后的等待窗口内，裁判返回 `success=true`，执行器据此结束本局。`success_time` 是该确认帧的仿真秒。`hold.start_frame / confirmed_frame` 分别定位连续段起点和确认帧，`longest_s` 是记录里最长连续段的秒数。记录器应覆盖夹持转换、打断稳定段的动作和宣布后的截止帧。

`success_once` 表示所记录的帧是否曾提供足够的保持证据，`success_at_end` 表示所记录的末帧是否同时满足全部必需条件。离线回放比实际停止点更长时，后续移出篮子会改变末帧列，主结果仍取首次合法确认。确认帧先于基于这帧发出的决策，预算检查看到该帧为止的用量。先超限则为有效失败，`budget_exceeded` 记录超出的键。`budget_limits` 列出导致终止的上限，旧文件无法归因时记 `unknown`。决策缺少价格时按已知费用检查，`cost_complete=false` 标明缺价。

裁判先核对任务 ID、版本、赛道、初态和物体集合。初态摘要失配归入仿真故障，错发题面归入基础设施故障。宣布后在等待窗内提前写入 `end.reason=subject_done` 也属于执行故障。故障局输出 `valid=false`，可按同一重复序号重跑。

逐步执行时，用同一个入口传入**截至该步**的记录。每个前缀包含当前为止的全部帧、决策，`end` 可省略。返回的 `reason=running` 表示还需推进。停止时，`stop_frame` 指向主判定包含的最后一帧（无帧时为 -1），`stage_reached` 给出截至该帧的最远步骤。磁盘上的报告入口仍要求完整 JSONL，以免半写入的文件进入分母。

```python
from rrl.judge import judge
from rrl.trace import Trace

prefix = Trace(header, frames_so_far, decisions_so_far)
verdict = judge(task, prefix)
```

命令行默认从当前目录的 `tasks/<task_id>` 找题，可用 `--task` 指定归档版本。`--override` 可重复使用，接受 `target`、`success.hold_s`、`budget.<字段>`、`conditions.<条件名>.params.<参数名>`。例如 `--override conditions.at_rest.params.max_speed=0.02`。覆盖值经过与原参数相同的校验，只在这次调用中生效。改判保持阈值时，原局宣布后的物理等待窗按录制时的任务参数还原。结果保留覆盖项。

## 从尝试到报告

报告递归读取指定目录的 `*.jsonl`，按赛道、考生类型和名字分组，输出 `report.md` 和 `report.json`。同一初态、重复序号内，选择编号最大的有效 attempt；若全部故障，该试次记为待补。汇总同时给出已记录试次数、有效分母、待补局号、历次故障、重跑次数和重跑后选用的局号。每个试次的重跑数取末次编号减 1。若编号中间缺档，另列缺档数，不推断缺档尝试的结果。重复局号或同一试次的 attempt 重号会报错。表中破折号或 JSON 的 null 表示该值无定义或缺少计价。

| 指标 | 算法和证据 |
|---|---|
| 标准成功率 | 成功局数 ÷ 有效局数。组内、逐初态和配对描述中的局成功率均附有效局数 n 和双侧 Wilson 95% 区间。n=0 时率和区间均为空。`success_ids / valid_ids` 列出分子和分母。 |
| pass^1、pass^k | 每个初态有 n 个有效重复，成功 c 次，估计值为 C(c,k)/C(n,k)，c<k 时分子为 0。对 n≥k 的初态等权平均，逐态列出 n、c、局号，n<k 的初态另列。默认 k=3，可用 `report --k 2` 修改。pass^1 使用所有 n≥1 的初态；各初态有效局数不等时，它可能与标准成功率不同。重叠的 k 元组合共享试次，这个等权估计没有独立二项分母。 |
| 动作用时 | 成功局首个达标连续段的起点减首个观测的仿真秒。药店参考解的动作时间是 0.7 秒，确认成功时间是 1.3 秒。 |
| 推理用时 | 各次 `wall_end - wall_start` 之和。 |
| 每次成功的花费 | 全部有效局美元总额 ÷ 成功局数，计入有效失败局的费用。有缺价时列已知费用小计和缺价局号，完整单位成本留空。 |
| 每次成功的用时 | 全部有效局各自首末帧之间的实际仿真秒数之和 ÷ 成功局数。推理秒数另栏同算。 |
| 最远步骤 | 对每个被选有效局，统计实际停止点前按顺序达到的阶段数。0 表示尚未完成第一步；未声明阶段的任务省略分布。 |
| 因上限结束 | 分别统计因 `max_sim_s`、`max_decisions`、`max_cost_usd` 结束的被选有效局，同一事件触发两项时两列均记。类别未知单列。 |
| 配对差值 | 保留两侧在共同初态上的描述性成功率，取左减右，再对共同初态等权平均。若同一 ID 出现互相冲突的实测摘要，该初态单列。 |

`compare report_a.json report_b.json` 从两份报告里选相同任务、任务版本、裁判版本和赛道的组，按 **(初态，重复序号)** 对齐已选的有效尝试。若两侧都有实际初态摘要，只有摘要一致才进入检验。输出四格计数、配对局号和未匹配原因。令 b 为仅左成功数，c 为仅右成功数，双侧精确 McNemar 的 p 值为 `min(1, 2 × P[Bin(b+c, 0.5) ≤ min(b,c)])`。有配对且 b+c=0 时 p=1，无有效配对时 p 为空。一份报告包含多个考生时也会输出相应比较。

JSON 的 `episodes[episode_id].trace_path` 和 Markdown 逐局记录的轨迹链接将统计量对应回原始文件。相对路径从报告所在目录解析。拿到失败局后可运行 `judge` 查看每条条件的证据帧。

## 加一个条件类型

在 `rrl/judge/predicates.py` 添加函数，签名为 `(trace, task, params) -> Iterator[bool]`，按时间顺序为每一帧给出一个布尔值。处理抓取历史时将状态放在该次迭代内，保障同一轨迹反复判分的结果一致。把函数和参数名登记到 `PREDICATES`。有新单位或新引用类型时，在 `Task.validate_scoring` 中补上参数范围与引用校验。

在任务 YAML 中写入条件名、类型、参数和依据原文。若该条件决定成功，将名字加入 `success.all`。最后用一对只改变该条件的轨迹，断言分项证据和总体判定，再跑全套 pytest。只增加一个能从现有信号计算的报告指标时，可直接读取 Trace 实现。
