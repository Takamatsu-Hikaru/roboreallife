# 仓库料箱交接（warehouse_tote_v0）参考图

图片目录：`out/refs/warehouse/`（共 17 张，均已用 PIL 校验为有效图片、短边 ≥ 400 px，并逐张目视确认内容）。
用途：仅作建模参考（几何、材质、颜色、杂物、灯光、布局）。厂商/新闻图片有版权，不要直接放进产出物；Wikimedia 图片的许可写在表里。
对照的仿真画面：`out/panorama/warehouse_tote_v0/`（overview、cell、amr、conveyor、hall 等）。

类别：1 = Agility Digit 在 GXO 的真实工位（AMR → 输送线）；2 = 其他 AMR/AGV 搬料箱；3 = 输送线；4 = 周转箱/KLT；5 = 仓库环境（货架、地面标线、灯光）。

| 文件 | 内容 | 来源页面 | 类别 |
|---|---|---|---|
| 01_digit-gxo-amr-tote-handoff.jpg | Agility 官方图：穿 GXO 红色反光背心的 Digit 端着浅蓝色周转箱（箱内有灰色隔板），左边是黑色多层 AMR 货架车，顶层有触摸屏、红色急停，层板边有绿色指示灯条；背景是成排银灰色输送线、AprilTag 式定位码、高棚灯 | https://www.agilityrobotics.com/content/digit-moves-over-100k-totes | 1 |
| 02_digit-gxo-picking-tote-from-amr-shelf.jpg | Digit 从 AMR 下层取浅蓝色带竖筋的周转箱。AMR 是黑色立柱框架小车，蓝色底盘，上层有显示屏和急停；地上铺深灰色橡胶垫，橙色塑料围挡圈出工作区，背景白墙、红色立柱、银灰色输送线 | https://newatlas.com/robotics/agilitys-humanoid-robots-are-now-handling-spanx | 1 |
| 03_digit-spanx-closeup-tote-grip.jpg | 近景：Digit 的夹爪扣住周转箱上沿；可看清箱子材质（浅蓝 PP、竖筋）和 AMR 层板 | 同上 | 1 |
| 04_digit-placing-tote-on-roller-conveyor.jpg | Digit 把浅蓝色周转箱推上银灰色辊筒输送线。辊筒密排、镀锌色，两侧是冲孔钢侧板；线高约到 Digit 胸口下方；地面深灰橡胶垫，后面是橙色围挡、白墙和卷帘门 | https://www.agilityrobotics.com/content/gxo-signs-industry-first-multi-year-agreement-with-agility-robotics | 1, 3 |
| 05_digit-lineside-blue-klt-factory.jpg | Agility 官网 Solutions 页视频封面（看起来是 CG 渲染，只参考布局）：多台 Digit 在工厂线边，蓝色 KLT 料箱成堆放在托盘上，银色不锈钢工作台和辊道，高棚灯 | https://www.agilityrobotics.com/solutions | 1, 4 |
| 06_agv-transfers-klt-to-roller-conveyor.jpg | 德国工厂的 AGV（载 2 个 KLT）把蓝色 KLT 箱送上一段铝型材辊道，辊道两侧有导向杆（Wikimedia，CC BY-SA 3.0 de） | https://commons.wikimedia.org/wiki/File:FTF_fuer_2_KLT.jpg | 2, 3, 4 |
| 07_locus-amr-totes-shelving-aisle.jpg | Locus AMR（白/黄立柱、黑色底盘）在蓝色货架通道里，载着纸箱料箱，地面是抛光混凝土 | https://locusrobotics.com/ | 2, 5 |
| 08_locus-array-shelving-aisles.jpg | Locus Array：成排银灰色钢层架、窄通道，地面浅灰，顶部成排灯 | 同上 | 2, 5 |
| 09_amr-carrying-cartons-warehouse-floor.jpg | Locus Vector 载着纸箱在浅色地面上行驶，背景是托盘和纸箱堆 | 同上 | 2, 5 |
| 10_gravity-roller-conveyor-guide-rails.jpg | Hytrol 无动力辊筒线弯道：密排镀锌辊筒，两侧有可调导向护栏，银灰色侧板 | https://www.hytrol.com/products/conveyor/gravity-conveyor/ | 3 |
| 11_conveyor-hall-led-highbay.jpg | 大型配送中心里多条银灰色辊筒线，屋顶成排 LED 灯管，远处纸箱堆 | 同上 | 3, 5 |
| 12_blue-frame-skatewheel-conveyor.jpg | 蓝色喷漆机架的滚轮（skate wheel）输送线弯道——说明蓝色机架也常见，但 GXO 现场是银灰色（对照 04） | 同上 | 3 |
| 13_pallet-racking-floor-markings.jpg | 托盘货架通道：深蓝立柱 + 橙色横梁，立柱底部有护角；地面浅色抛光混凝土，白色箭头和蓝色斑马线 | https://www.mecalux.com/pallet-racking | 5 |
| 14_highbay-pallet-racking-lighting.jpg | 高位托盘货架（6–7 层），白色屋面、成排条形灯，浅色地面 | 同上 | 5 |
| 15_eurobox-on-steel-shelving.jpg | 蓝色欧标周转箱放在灰色钢层架上，可看箱壁加强筋、把手口和标签位（Wikimedia，CC BY-SA 3.0） | https://commons.wikimedia.org/wiki/File:A_Eurobox_on_a_row_of_standard_depth_industrial_shelving.jpg | 4 |
| 16_klt-rl-container-render.jpg | 标准 RL-KLT 料箱产品图（蓝色，加强筋、底部结构清楚；Wikimedia，CC BY-SA 3.0 de） | https://commons.wikimedia.org/wiki/File:Serie_r_klt_6429.png | 4 |
| 17_stacked-euro-totes-trolley.jpg | 平板车上堆叠的灰色和蓝色欧标箱，看堆叠时的错位和颜色（Wikimedia，CC BY-SA 3.0） | https://commons.wikimedia.org/wiki/File:A_stack_of_industrial_totes,_including_Euroboxes,_on_a_platform_trolley.jpg | 4 |

## 与当前仿真画面的差距

1. **AMR 的形状不对。** GXO 现场的 AMR 是一辆黑色立柱框架的多层货架车：蓝色矮底盘，上面 2–3 层层板，顶层有触摸屏和红色急停，周转箱放在中下层（01、02）。Locus 等同类 AMR 也是"底盘 + 高立柱/货架"（07）。我们的 AMR 是一个矮的黑色方盒加灰色顶板，箱子放在顶面，高度和样子都对不上。
2. **周转箱的样子不对。** GXO 用的是浅蓝色（偏青）直壁塑料箱，侧壁有竖向加强筋，箱内有灰色隔板（01、02、03）。我们是饱和的深蓝色箱子，里面装一个纸箱，下层还有一只红箱。欧标/KLT 箱的筋条、把手口和底部结构可参考 15、16、17。
3. **输送线的颜色和细节不对。** GXO 现场的辊筒线是银灰色镀锌件，辊筒排得很密，两侧是冲孔钢板侧板（04、01 背景）。我们是深蓝色喷漆机架，辊筒间距偏大。蓝色机架在别处确实存在（12），但这个案例应该用银灰色。
4. **场景太暗，墙面配色不对。** 真实仓库是高大的白墙厂房，屋顶钢桁架上成排高棚灯，整个空间很亮（01、02、11、14）。我们的房间偏暗，墙下半部是深蓝色色带，地面只有几块聚光灯光斑。
5. **地面和隔离方式不对。** 真实工位铺深灰色橡胶垫拼块，外围是抛光浅色混凝土，用橙色塑料围挡圈出机器人工作区（02、04）。我们是斑驳的深灰地面、黄色框线和黄色防撞立柱，GXO 现场图里没有看到黄色立柱。
6. **背景内容不对。** 真实工位背后是成排的输送线、料箱堆和卷帘门（01、02、04），不是摆满纸箱的托盘货架。托盘货架本身的配色（深蓝立柱 + 橙色横梁）我们做对了（13），但真实货架高得多、放的是整托盘货物（13、14），不是零散纸箱。
7. **缺少定位标识和设备细节。** 真实输送线侧面和地面上贴着黑白方形定位码（AprilTag 一类），AMR 层板边有绿色指示灯条（01、02）。我们都没有。

## 建模要点与缺口

- **真实工作流（来源写明）**：AMR 把装货的周转箱从拣货区送到 Digit 工位，Digit 从 AMR 上层或下层取箱，放到输送线上；下游堵塞时把箱子码放到旁边地面（Agility 官网 2025-10、2025-11）。GXO 现场已搬运超过 10 万个箱子（Agility 2025-11）。报道称 AMR 看起来是 6 River Systems 的 Chuck（The Robot Report，属于媒体判断，没核实）。
- **尺寸（估计）**：04 里输送线辊面高约 0.75–0.85 m；02 里 AMR 下层板离地约 0.3–0.4 m，上层约 0.9–1.0 m；周转箱约 600×400×300 mm 级别（按 Digit 身高约 1.75 m 估，Digit 身高为厂商公开数据，没在本次来源里核对）。这些都是看图估的。
- **没找到的**：Schaeffler 工厂里 Digit 的实拍照片（只找到文字报道）；GXO 现场的全景俯视图（官方图都是近景）；GXO 所用周转箱和 AMR 的型号与准确尺寸。
