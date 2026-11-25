# 居家厨房演示参考

演示取自日常收拾台面的一段动作。固定底盘的 Galbot 用右手从岛台拿起旅行杯，抬离台面，移到旁边的沥水垫，直立放稳再松手。岛台上的石英台面、沥水垫和旅行杯参与这段操作。水槽、炉灶、柜门和餐具提供居家语境，当前按静态陈设建模。 [场景生成器](../../scenes/home_kitchen_v0/build.py) · [任务定义](../../tasks/home_kitchen_demo_v0/task.yaml) · [演示脚本](../../tools/home_demo.py)

## 动作和画面参考

| 案例 | 本场景借鉴的做法 |
| --- | --- |
| Physical Intelligence π₀.₅ 实拍住宅 | 从厨房台面拿起餐具，移到水槽。演示取其中一次短程转放，用近处沥水垫承接旅行杯。 [住宅演示](https://www.pi.website/blog/pi05#generalization-to-new-homes) |
| BEHAVIOR-1K | 午餐盒任务把备餐板、容器和食物放在同一操作台。Rs 公寓示意图把厨房设施沿墙布置，可用少量餐具和木地板交代住宅尺度。 [午餐盒演示](https://behavior.stanford.edu/challenge/tasks/12_preparing_lunch_box.html) · [家务演示库](https://behavior.stanford.edu/challenge/tasks/index.html) · [Rs 公寓俯视](https://behavior.stanford.edu/assets/scenes/birds-eye-views/Rs_int.png) |
| RoboCasa | 参考图 1 的岛台、凹进的柜脚、成套柜面和墙边水槽。亮台面、深灶面、木地板各有自己的纹理和反光。 [场景图和论文](https://robocasa.ai/assets/robocasa_rss24.pdf#page=1) |
| Figure Helix 洗碗机 | 实拍把单件餐具从抓取、抬离、移动到放进支撑处连成一段。居家演示用台面近景让手、杯子和落点同时入镜。 [动作演示](https://www.figure.ai/news/helix-loads-the-dishwasher) |
| 星海图 Galaxea R1 Lite | 真实餐厨画面中，水槽、灶台和台面小物件各自成组。参考其布置密度，中央抓取区留空。 [实拍图 2b](https://arxiv.org/html/2509.00576v1/data_collection.png) · [数据说明](https://huggingface.co/datasets/OpenGalaxea/Galaxea-Open-World-Dataset) |
| AgileX PiPER-X 双臂 | MM-ABC 的真实厨房关键帧展示拿起食品盒、加盖和入柜。可参考厨房各操作面的摆放和物品转放顺序。 [实拍图 9](https://arxiv.org/html/2609.35652v1/real_exp_whole.png) · [设备与任务说明](https://arxiv.org/html/2609.35652v1#S6.SS3) |
| 宇树 Unitree G1 Dex3 | 实机遥操作将刚性纸盒移进收纳筐，头部和腕部共同记录抓取与落点。 [桌面收纳数据与预览](https://huggingface.co/datasets/unitreerobotics/G1_Dex3_ObjectPlacement_Dataset) |

## 材质和运行

侧窗开口让日光落到室内，并由窗框投下阴影。暖色柜下灯照亮瓷砖和水槽，岛台用哑光石英压低反光，杯身和不锈钢杯口用不同粗糙度表现各自高光。木地板使用 Dimitrios Savva 的 Poly Haven Wood Floor。仓库收录了 CC0 的 1K 颜色、OpenGL 法线和粗糙度原图，生成时降低木色饱和度和法线强度，提高最低粗糙度以减弱尖锐反光。 [Wood Floor](https://polyhaven.com/a/wood_floor) · [许可](https://polyhaven.com/license) · [原图来源清单](../../assets/third_party/polyhaven_wood_floor/source.yaml)

摩尔上的演示沿用仓库的 MJCF 场景、MuJoCo 4 物理、Filament 快档和 Mitsuba CPU 真档。BEHAVIOR 的 OmniGibson 依赖独立的 Isaac Sim 栈，场景和物体库含需要按上游许可使用的加密资产。RoboCasa 虽使用 MuJoCo，但有自己的 robosuite 依赖、任务接口和约 10 GB 的厨房资产包，其论文高清场景图使用 Omniverse。本场景参考这些项目的布局和动作，以本仓库的几何与控制接口实现，实拍和论文画面仅作参考。 [摩尔入口](../../tools/moore.ps1) · [BEHAVIOR 技术栈与资产](https://behavior.stanford.edu/getting_started/important_concepts.html) · [RoboCasa 安装和许可](https://github.com/robocasa/robocasa#installation)

台面布局可供后续扩展杯盘归置、餐盒装盘或食品盒收纳。入柜需要可动门和抓取面，清洗或倒水需要水流与容器状态，跨台面搬运需要先接通底盘与导航。这些各自属于后续演示。
