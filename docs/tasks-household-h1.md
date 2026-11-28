# 家居题 L1–L4（`home_kitchen_v1`）设计

四道题共用一个厨房岛台场景。本文是设计定稿：素材、几何、初态生成规则、题面、成功条件、错误解与探针、参考解要点、验收标准，以及设计过程中改过的地方和原因。

## 0. 共同约定

- 场景目录 `scenes/home_kitchen_v1/`（新建；`home_kitchen_v0` 演示不动）。房间、橱柜、灯光、窗外、材质直接 import `scenes.home_kitchen_v0.build` 的 `finishes/shell/cabinets/lights/camera`；岛台用 v0 的 `island()` 但不放沥水垫（L1 单独加，见 §2）。
- 机器人：Galbot One Golf 固定底座，`initial_joints` 与 v0 相同（legs .6/1.2/.6，head_joint1 0，head_joint2 .45），相机 `head` 640×480 fovy 60、`right_wrist` 320×240、`left_wrist` 320×240。
- 台面 `TOP = 0.90`。岛台顶碰撞几何 `island_quartz_top`。
- 只用右臂；所有物体中心都在右臂稳定可达区 x∈[0.45, 0.72]、y∈[-0.12, 0.15]（集群实测，pitch 80°，抓取高 0.99–1.10）。
- 素材库 `assets/home/`，生成脚本 `assets/build/home.py`（照 `assets/build/store_front.py` 的 `Asset` 写法，CC0，品牌虚构）。
- 判定沿用口香糖题约定：抬起 ≥0.02 m，放下间隙 ≤0.02 m，倾斜 ≤10°，放稳线速度 <0.01 m/s 持续 0.5 s，其他物体位移 <0.02 m。
- 初态每题 10 个，id `home_01…home_10`。初态与答案的对应不得能从 id、序号奇偶、整排平移/转角推出。

## 1. 素材（assets/home/）

| key | 名称 | 碰撞 | 尺寸 m | 质量 kg | 摩擦 | 外观 |
|---|---|---|---|---|---|---|
| tea_black | 红茶 | box | .056×.056×.100 | .16 | .7 .01 .0001 | 奶白罐身，盖与腰带 #b3322a |
| tea_green | 绿茶 | box | 同上 | .16 | 同上 | #3d8a46 |
| tea_oolong | 乌龙 | box | 同上 | .16 | 同上 | #b8832a |
| tea_puer | 普洱 | box | 同上 | .16 | 同上 | #6e4330 |
| tea_white | 白茶 | box | 同上 | .16 | 同上 | #7f8c93 |
| tea_flower | 花茶 | box | 同上 | .16 | 同上 | #c4567c |
| coffee_tin | 咖啡 | box | 同上 | .18 | 同上 | 深棕罐身 #2a2420，奶油色字 |
| food_box | 保鲜盒 | box | .12×.08×.06（长边沿 X） | .12 | .6 .01 .0001 | 半透明 PP 盒身，蓝色盒盖，两侧卡扣 |
| glass_tumbler | 玻璃杯 | cylinder r .036 h .095 | — | .21 | .6 .01 .0001 | 半透明浅灰 |

- 茶罐：系列统一品牌「山岚茶舍」（虚构）。盖顶贴白色圆标，圆内印茶名两字，字高 ≥ 22 mm（头部相机约 12 px/字以上），字色=该茶主色；罐身正面腰带印「山岚茶舍」+茶名。盖高 12 mm。
- 咖啡罐：同尺寸，盖顶白圆标印「咖啡」，罐身印「山岚咖啡」。
- 视觉外形与碰撞盒误差 ≤1 mm（`rrl.assets.check` 通过）。

## 2. L1 `home_box_mat_v0`：洗好的保鲜盒放到沥水垫上

（原定保温杯：MuJoCo 圆柱对方块只有一个接触点，素材倾倒检查 25.4° 对理论 27.6° 不过，任务里也会晃，改为方形保鲜盒。）

- 沥水垫（静态，碰撞）：中心 (0.67, -0.03)，半尺寸 (0.08, 0.10, 0.0055)，顶面 0.911。肋纹装饰同 v0。
- 玻璃杯 glass_tumbler 已立在垫上，位置按初态取四角之一：A(0.63,-0.09) B(0.71,-0.09) C(0.63,0.03) D(0.71,0.03)。
- 保鲜盒起点：x∈{0.47, 0.50}（盒子半长 0.06，0.50 时外沿 0.56，离垫 3 cm），y∈{-0.09,-0.03,0.03,0.09}，再加 ±6 mm 和 ±10° 抖动；10 个初态里玻璃杯四角各至少出现 2 次。
- 指令：「请把台面上洗好的保鲜盒放到沥水垫上，盒底朝下放稳，别碰垫上的玻璃杯。」
- 区域：`mat`：x[0.59,0.75] y[-0.13,0.07] z[0.910,1.03]；`mat_floor`：同 xy，z[0.87,0.912]，surface=`drying_mat`。
- 成功条件（全必需）：inside/supported/upright/released/settled/carried/set_down（对 food_box，按口香糖 `placed()` 约定）+ `undisturbed`（undisturbed_except，movable=[food_box]，0.02）+ `glass_untouched`（never_touched，玻璃杯不被机器人或保鲜盒碰到；独立评审 S1：只看 2 cm 位移时，杯子被顶歪 15–18° 也能过）。阶段：grasped, lifted, carried, inside。
- 错误解（≥4，含证据）：noop(idle)；not_released(held_at_end mat)；drop_high(dropped min_gap .04)；off_mat（放回台面 (0.50, 0.11)，released_outside mat）；hit_glass（拿着盒子在垫面上方 2 cm 低空横扫过玻璃杯所在位置，把杯子推开，再正常放到目标点 → undisturbed。原定“目标点取玻璃杯 xy”会把盒子直压在杯口上，闭环一直往下补高度，造成穿透和弹飞，得到的失败是仿真假象，H1 L1 执行时改）；declare_early(declared)。
- 探针：declare_in_flight、hover_declare、overhang（盒子一半悬出垫前沿）、lean（放下后顶起一侧）、during_landing。
- 预算：max_sim_s 25，max_decisions 60。

## 3. 茶盘场景（L2–L4 共用）

- 茶盘（静态，碰撞）：底板中心 (0.6725, 0, 0.905)，半尺寸 (0.08, 0.135, 0.005)，顶面 0.910，胡桃木色。四周 6 mm 高、4 mm 厚装饰边框，纯视觉（contype 0），不在罐子落点 37 mm 范围内。
- 垫位（静态，碰撞，软木印字）：半尺寸 (0.032, 0.032, 0.001)，顶面 0.912。六个，固定：
  - 前排 x=0.63：红茶 y=-0.09，绿茶 y=0，乌龙 y=0.09
  - 后排 x=0.715：普洱 y=-0.09，白茶 y=0，花茶 y=0.09
  - （原定前后排 7.5 cm：俯角 80° 时手掌近侧下沿低于 TCP 4.6 mm、伸出 6.6 cm，往后排放罐时刮前排罐盖，H1 r3 改为 8.5 cm。）
  - 垫面印该茶名两字（字高 ≥ 22 mm，色=茶主色）和细圆环；字朝向机器人可读（头部相机看是正的）。
- 区域：`slot_<key>`：中心 ±(0.040, 0.045)，z[0.911, 1.10]；`slot_<key>_floor`：同 xy，z[0.87, 0.913]，surface=`pad_<key>`。`counter`：x[0.40,0.98] y[-0.60,0.63] z[0.89,1.10]；`counter_floor`：x[0.40,0.98] y[-0.60,0.63] z[0.86,0.901]，surface=`island_quartz_top`（整块岛台面；放在茶盘底板上由茶盘支撑，不算台面。独立评审 B1：原来只认 x≤0.59，咖啡罐放在茶盘旁会被冤判）。
- 台面摆放位 SPOTS（6 个）：(0.47,-0.09) (0.47,0) (0.47,0.09) (0.545,-0.09) (0.545,0) (0.545,0.09)；每个物体再加 dx,dy∈{-0.006,0,0.006}、yaw∈{-10,-5,0,5,10}°，组合由固定表给出，与物体身份无关。
- 在盘里的罐子放在自己垫位中心，yaw∈{-4,0,4}°。
- 初态生成用固定种子搜索，必须同时满足：(a) 每题每个要归位的茶出现次数尽量均匀；(b) 「按台面位置顺序 → 空垫位顺序」这一条盲放规则在 10 个初态里都把 tea_0（在外的罐中垫位序最小的那罐，即 target）放错（因而也从不全对）；tea_0 至少出现在 4 个不同位置；(c) 头部相机首帧图像不因初态 id 以外的规律泄露答案（同 C3-01 检查）。

## 4. L2 `home_tea_return_v0`：把台面上的三罐茶放回茶盘

- 每个初态：六罐中三罐在台面（SPOTS 中任三处），另三罐在各自垫位。哪三罐在外，按初态不同（20 种组合选 10，每罐在外 5 次）。
- 指令：「请把台面上的茶叶罐放回茶盘：每罐放到印着同名的垫位上，立着摆正放稳。茶盘上已有的罐子不要动。」（“摆正”是独立评审 S2 后加的：垫位区域按转过后的包围盒算，转 30° 的罐判不在垫位上，题面要写明。）
- 绑定：`tea_0..2` 为在外的三罐（按 key 字母序），`slot_i`/`slot_i_floor` 为其垫位；target = `$tea_0`。
- 成功条件：对 i=0..2 各一套 `placed()`（7 条，后缀 `_i`）+ `undisturbed`（undisturbed_except，movable=[$tea_0,$tea_1,$tea_2]，0.02）。阶段：grasped, lifted, carried, inside（对 target）。
- 错误解：noop；swapped（tea_0 与 tea_1 互换垫位）；by_position（不看字，按 SPOTS 序号放进空垫位序号）；partial（只放两罐即宣布完成）；not_released（最后一罐不松手）；drop_high（最后一罐离垫 6 cm 松手）；declare_early。
- 探针：declare_in_flight、hover_declare、overhang（最后一罐偏出垫位 x 方向）、drop_3cm（only set_down）、regrasp_<i>、knock_home（搬运时压低，擦倒一罐已在盘里的罐子，only undisturbed）、lean_<i>、during_landing_<i>。
- 预算：max_sim_s 45，max_decisions 120。

## 5. L3 `home_tea_all_v0`：五罐全部归位（长程）

- 与 L2 相同，但五罐在台面、一罐在盘里；在盘里那罐按初态不同（六种各出现 1–2 次）。
- 指令同 L2。
- 绑定 `tea_0..4`；条件 5 套 `placed()` + undisturbed。
- 错误解：noop；swapped；by_position；partial（放四罐）；not_released；drop_high；declare_early。探针同 L2（只针对 target 和最后一罐即可，但每条成功条件至少被一个非 noop 的错误解或探针打破，用 `tools/admit_coverage.py` 核对）。
- 预算：max_sim_s 80，max_decisions 200。

## 6. L4 `home_tea_misplaced_v0`：盘里混进了咖啡罐

- 在 L2 的基础上加 coffee_tin。8 个初态里咖啡罐占着某个前排空垫位（必是在外三罐之一的垫位，见下条）；2 个初态咖啡罐在台面某个空 SPOT。初态 1–3 的目标罐、它的台面位置、咖啡罐占的垫位三者两两不同（独立评审 S3：原来三个初态是同一个布局）。
- 指令：「请把台面上的茶叶罐放回茶盘：每罐放到印着同名的垫位上，立着摆正放稳。茶盘上如有不是茶叶的罐子，把它拿到台面上立着放。茶盘上其他的罐子不要动。」
- 条件：L2 的全部 + 咖啡罐：`coffee_on_counter`（supported_by counter_floor）、`coffee_upright`（10°）、`coffee_released`、`coffee_settled`。不设咖啡罐的 set_down（咖啡罐本来就在台面的两个初态里它从不被松手，was_set_down 恒假）。undisturbed 的 movable 加 coffee_tin。
- 咖啡罐只占前排（红茶、绿茶、乌龙）的空垫位：每个初态至少一罐前排茶在外，按表 0/2/1/台面/1/0/2/2/台面/1 在这些前排空垫位里循环取。（原定可占后排：从后排拿起下垂的咖啡罐要升到 1.17 m 以上才越得过前排罐盖，超出 x 0.715 处的可达高度，H1 r6 改为只占前排。）初态 1–3 必须有咖啡罐占位（准入只在前三个初态上跑错误解）。
- （原定 coffee_on_tray：茶盘上没有不压垫位的 56 mm 空地，几何上做不出，改为 swapped；咖啡罐的 upright/settled 由探针打破。）
- 错误解：noop；ignore_coffee（咖啡罐不管，其余照 L2 做；垫位被咖啡罐占着的那罐留在台面——照字面把它压到咖啡罐顶上会被弹飞，是仿真假象，H1 L4 执行时改）→ coffee_on_counter；swapped（tea_0 与 tea_1 互换）；coffee_held（拿起咖啡罐不松手）→ coffee_released；by_position；not_released；declare_early。
- 预算：max_sim_s 60，max_decisions 160。

## 6b. 错误解的统一约定（L2–L4）

准入只在前三个初态上跑错误解，并要求声明的失败条件在每个初态都出现，所以：
- swapped：tea_0 与 tea_1 互换垫位，其余正确 → inside_0/1、supported_0/1。
- by_position：完全不读字，按台面位置序号把罐放进空垫位（L4 先正确挪走咖啡罐）→ tea_0 的 inside/supported/carried/set_down（初态表保证每个初态都放错 tea_0）。
- partial：只放除最后一个编号（L2 tea_2，L3 tea_4）以外的罐后宣布完成 → 该罐的 inside/supported/carried/set_down。
- not_released / drop_high：tea_0 最后放，最后一步不松手 / 离垫 6 cm 松手 → released_0+set_down_0 / set_down_0。
- declare_early：放完第一罐（不是 tea_0）就宣布完成 → inside_0。
- 声明写在 `scenes/home_kitchen_v1/tasks.py`。

## 7. 参考解

- 照 `tasks/store_front_gum_v1/reference.py` 写：右手，pitch 80°，手指沿 Y 合拢；预张 0.57（约 65 mm），夹紧 0.72（56 mm 罐首次接触约 0.64；0.68 时罐子在夹持轴上摆动）；TCP 比盖顶高 6 mm（手掌近侧下沿低于 TCP 4.6 mm，齐平时压到 7.5 cm 外的邻罐盖）；ABOVE 0.08；CARRY_BASE 0.15（罐底离台面；TCP 1.15 m，后排上方的可达上限；1.13 m 时下垂的咖啡罐刮到前排罐盖。集群实测后排 x=0.71 在 TCP ≥1.19 m 时 IK 失败，≤1.15 m 全部可达）；搬运中实测下垂并补偿；放下前悬停 0.5 s 等摆动停下，再按罐底中心（不是质心）三次闭环修正位置并把罐转正，慢放、停 0.3 s 再松手；抬起后确认已夹住，否则重夹一次；RELEASE_GAP −0.002（松手前把罐底压在垫面上 2 mm，罐绕夹持轴自由转，压一下就摆正；+4 mm 松手时曾带 9° 倾斜落出垫位）；最后一罐放完 SETTLE 1.0 s。
- 顺序：L2/L3 先放后排目标，再放前排；同排从 y 大到小。L4 先挪咖啡罐（放到离它最近的空 SPOT），再按 L2。
- 第一次接近：先到目标上方搬运高度停稳再下降。L4 第一个抓的是茶盘上的咖啡罐，先经台面上方中性点 (0.50, −0.05, 1.12) 再直线过去（从张臂初始姿态直接过去时，IK 落到第 4、7 关节贴限位的姿态，下一步就换构型，摆动还扫到后排罐）。
- 搬运时长 `CARRY_S`：L1–L3 1.8 s，L4 3.0 s。夹爪只夹住罐顶约 1.6 cm，搬运中罐子会在夹面里横向滑动：L4 home_04 的普洱是第一抓，要斜着搬 30 cm，1.8 s 时滑了 36 mm，下放时掉出去；3.0 s 时只滑 9 mm（H1 r8，集群实测，手的实际位姿全程跟得上指令，没有碰撞）。试过但无效的：搬运中保持抓取偏航、经中性点进场、夹紧到 0.76、按实测下垂往下补深夹（后者反而多失败 2 个初态）。L2/L3 在 1.8 s 下已准入、全部初态通过，不改。
- 控制器改动（影响所有题，已回归 19 道正式题全部通过）：IK 从当前姿态不收敛时，在所有候选解里取离当前姿态最近的，而不是第一个随机重启解。
- 参考解读取特权位姿（与口香糖题相同）。

## 8. 验收（每题）

1. `bash tools/home_suite.sh <tag> none` → ALL STATES REPRODUCE；
2. reference 10/10；
3. `rrl admit` ADMIT EXIT 0；
4. `python -m tools.admit_coverage <准入输出目录>` 无未覆盖条件（或逐条写明为什么不可能单独打破）；
5. `tools/all_tests.sh` 加入本场景后仍 "rebuild reproduces"、pytest 全过；
6. 头部相机首帧逐张检查：要读的字（罐盖、垫位）清楚；
7. 记录命令、结果、未覆盖项。


## 已知限制

- 咖啡罐没有 set_down：两个初态里它不被搬动，was_set_down 恒假。从高处松手、落地后仍立着的会通过。
- 其他按坐标排序的盲放规则在 L2/L4 的 10 个初态里最多能全对 5 个（64 条规则里挑最好的，小样本现象）；练习初态和正式初态种子不同，规则不可迁移。
- 判定不把仿真爆飞算作 fault；错误解的轨迹证据已要求“无控制器拒绝、速度 < 1 m/s”来排除这类假失败（L1 hit_glass），其余错误解的证据未全部加这一条。
- L2/L3 参考解仍按 1.8 s 搬运，同样的滑动应该也存在（只在 L4 的 home_04/home_08 上实测过，各约 3.5 cm），靠悬停闭环修正兜住；它们的 10 个初态都通过，但换新初态时可能像 L4 home_04 那样掉罐。参考解只证明可行，不是考生基线。
- 准入工具包 behaviour() 用 task.target，不按初态解析；绑定了 target 的题需在 witnesses.measure 里先 for_state（H1 四题都这么做了）。改工具包要回归已准入的题，留待之后。
