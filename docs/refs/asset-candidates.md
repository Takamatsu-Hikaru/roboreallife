# 现成 3D 资产与贴图候选（便利店 / 包裹分拣 / 螺栓分拣 / 仓库）

下载位置：`out/asset_candidates/<类别>/<名称>/`（`out/` 不进 git）。每个文件夹里有：

- 原始压缩包或原始文件（Fuel/GSO/ambientCG 是 zip；Objaverse 是 glb；Poly Haven、IsaacGymEnvs、AWS 没有现成压缩包，按单文件原样下载）；
- `extracted/`：zip 解压结果（只解压，没有执行或打开其中任何程序文件；ambientCG 包里的 `.blend/.usdc/.tres` 没动）；
- `_source.yaml`：标题、作者、来源页、下载地址、许可、压缩包 sha256，格式仿照 `assets/third_party/*/source.yaml`。这些只是候选，正式用时再按现有格式写进 `assets/third_party/`。

检查方式（没有渲染）：OBJ 统计 `f` 行（多边形按 n-2 拆三角形）；glTF/GLB 读 accessor 的 count 和 POSITION min/max，并乘上节点变换；DAE 读 `<triangles>/<polylist>`，乘上场景节点矩阵和 `<unit>`。尺寸是轴对齐包围盒，顺序是文件里的 x × y × z。glTF 是 Y 轴朝上，DAE/OBJ 多数是 Z 轴朝上。另外看过缩略图：Poly Haven、GSO、Fuel 和 Sketchfab 的缩略图都看过，ambientCG 看的是颜色贴图。**没有在 MuJoCo 里加载过任何一个模型。** MuJoCo 原生读 OBJ/STL/MSH，glTF/GLB/DAE 要先离线转成 OBJ。

许可缩写：CC0 = CC0-1.0；CC-BY = CC-BY-4.0（必须署名）；BSD-3 = BSD-3-Clause（要保留版权声明）；MIT-0 = MIT No Attribution（不用署名）。

## 候选总表

### 便利店（卖场 + 收银台）

| 名称 | 类别 | 来源页面 | 下载地址 | 许可 | 格式 | 三角面数 | 尺寸 | 贴图 | 推荐用途 | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|
| objaverse_cash_register_lowpoly_black（Cash Register, wasabicats） | 收银 | https://sketchfab.com/3d-models/87562962d47e48b28cc1b874fa46a47f | https://huggingface.co/datasets/allenai/objaverse/resolve/main/glbs/000-159/87562962d47e48b28cc1b874fa46a47f.glb（其余 Objaverse 行的完整地址见各自的 `_source.yaml`） | CC-BY | GLB | 200 | 0.42×0.27×0.40（文件单位，看着像米，没核对） | GLB 内嵌 1 张 | POS 主机 + 钱箱 | 黑色电子收银机，有小屏、键盘、钱箱。面数极低，作者标签写了 convenience。**收银台首选** |
| objaverse_pos_register_numiteg（cash register [by Numiteg]） | 收银 | https://sketchfab.com/3d-models/93e2d04acb5541e1a12a181f8b1addc4 | HF Objaverse glb | CC-BY | GLB | 44,196 | 5.58×3.16×5.58（原始单位，含一块圆形展示底座） | 内嵌 6 张，22 个材质 | POS + 客显 + 刷卡器的外形参考 | 外观最像现代 POS（双屏、密码键盘、钱箱），但要删掉展示底座、缩放、减面 |
| objaverse_cashier_register_white（Cashier, YongG） | 收银 | https://sketchfab.com/3d-models/e308b3c816dc458e8b79a9116f8c106a | HF Objaverse glb | CC-BY | GLB | 463 | 0.038×0.040×0.047（要放大约 10 倍） | 内嵌 1 张 | 收银机 + 钱箱（备选） | 白色简模，带抽屉和客显杆 |
| polyhaven_CashRegister_01 | 收银 | https://polyhaven.com/a/CashRegister_01 | https://api.polyhaven.com/files/CashRegister_01（gltf 1k） | CC0 | glTF + bin | 9,927 | 0.60×0.62×0.62 m（和官方尺寸一致） | 1k diff/arm/nor，另有 glass 一套 | 钱箱抽屉的几何参考 | 复古机械收银机，不像现代便利店 |
| objaverse_paper_cup_with_lid（Paper Cup, camusic） | 咖啡 | https://sketchfab.com/3d-models/8bafbca3288c471f833ebb8071d55f24 | HF Objaverse glb | CC-BY | GLB | 2,460 | 152.6×169.7×157.7（原始单位，大概是 mm，×0.001） | 无贴图，纯色材质 | 纸杯 + **独立杯盖** | 杯和盖是分开的网格，可以直接做"盖杯盖"任务 |
| objaverse_paper_coffee_cup（jashmcirwin） | 咖啡 | https://sketchfab.com/3d-models/6b3afe782b204dfba87a03ddaf222958 | HF Objaverse glb | CC-BY | GLB | 3,056 | 2.15×2.22×2.15（原始单位，要缩放） | 2 个纯色材质 | 已盖好盖的成品杯 | 红杯白盖 |
| objaverse_coffee_machine_drip（maxdragon） | 咖啡 | https://sketchfab.com/3d-models/6784e4f16a7248518cd5ef1118a2198a | HF Objaverse glb | CC-BY | GLB | 942 | 20.8×32.5×39.65（×0.01 后约 0.21×0.33×0.40 m） | 内嵌 1 张 | 咖啡机占位 | 办公室滴滤机，不是便利店的自助咖啡机 |
| objaverse_coffee_maker_capsule（Dami3d） | 咖啡 | https://sketchfab.com/3d-models/29472731647d49eebccc6b5f8db95724 | HF Objaverse glb | CC-BY | GLB | 3,149 | 1.16×2.00×1.20（原始单位） | 内嵌 35 张，12 个材质（偏多） | 咖啡机占位（备选） | 家用胶囊机 |
| polyhaven_cigarette_pack | 小包装 | https://polyhaven.com/a/cigarette_pack | Poly Haven gltf 1k | CC0 | glTF | 11,956 | 0.056×0.103×0.029 m | 1k PBR | 小盒的几何（换贴图做口香糖/糖果盒） | 原贴图是虚构的香烟品牌，不要直接上架；对小盒来说面数偏高 |
| gso_Wrigley_Orbit_Mint_Variety_18_Count | 小包装 | https://app.gazebosim.org/GoogleResearch/fuel/models/Wrigley_Orbit_Mint_Variety_18_Count | https://fuel.gazebosim.org/1.0/GoogleResearch/models/Wrigley_Orbit_Mint_Variety_18_Count.zip | CC-BY（Google LLC 2020） | OBJ + MTL + PNG | 2,634 | 0.195×0.051×0.229 m | texture.png（扫描贴图） | 收银台旁的口香糖展示盒 | 真实扫描，尺寸可信；包装上有真实商标 |
| gso_Orbit_Bubblemint_Mini_Bottle_6_ct | 小包装 | 同上（GSO / Fuel） | …/Orbit_Bubblemint_Mini_Bottle_6_ct.zip | CC-BY | OBJ | 11,374 | 0.210×0.070×0.119 m | texture.png | 口香糖瓶装组合 | 有商标 |
| gso_Nestle_Candy_19_oz_Butterfinger_Singles_116567 | 小包装 | 同上 | …/Nestle_Candy_19_oz_Butterfinger_Singles_116567.zip | CC-BY | OBJ | 6,496 | 0.168×0.042×0.019 m | texture.png | 单根巧克力棒（扁平小件抓取） | 有商标 |
| gso_Little_Debbie_Chocolate_Cupcakes_8_ct | 小包装 | 同上 | …/Little_Debbie_Chocolate_Cupcakes_8_ct.zip | CC-BY | OBJ | 3,054 | 0.298×0.055×0.173 m | texture.png | 零食纸盒 | 有商标 |
| gso_Target_Basket_Medium | 购物篮 | 同上 | …/Target_Basket_Medium.zip | CC-BY | OBJ | 85,812 | 0.270×0.268×0.218 m | texture.png | ✗ | 是藤编收纳篮，不是塑料购物篮，面数也高。**不推荐** |
| fuel_Plastic_Cup（OpenRobotics） | 咖啡 | https://app.gazebosim.org/OpenRobotics/fuel/models/Plastic%20Cup | https://fuel.gazebosim.org/1.0/OpenRobotics/models/Plastic%20Cup.zip | CC0 | DAE | 284 | 0.074×0.075×0.130 m | 无 | 一次性杯的最低配占位 | 就是一个圆柱，质量差 |

### 包裹分拣

| 名称 | 类别 | 来源页面 | 下载地址 | 许可 | 格式 | 三角面数 | 尺寸 | 贴图 | 推荐用途 | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|
| fuel_Cardboard_box（OpenRobotics，作者 Nate Koenig / Cole Biesemeyer） | 纸箱 | https://app.gazebosim.org/OpenRobotics/fuel/models/Cardboard%20box | https://fuel.gazebosim.org/1.0/OpenRobotics/models/Cardboard%20box.zip | CC0 | DAE + PNG | 32 | 网格 0.397 立方，SDF 里缩放 (1.26, 1.01, 0.76)，实际 0.50×0.40×0.30 m | cardboard_box.png | 标准纸箱，可大量复制、任意缩放 | 低模加贴图，最适合做包裹主体 |
| objaverse_package_box_taped（Package Box Free, Duppy） | 纸箱 | https://sketchfab.com/3d-models/78440f26dbb64b9ea0edf1a218ab8090 | HF Objaverse glb | CC-BY | GLB | 2,544 | 0.195×0.063×0.133（原始单位，没核对） | 内嵌 3 张 | 有胶带、贴了面单的小包裹 | 胶带上印着俄文"ОСТОРОЖНО"（小心），国内或日本场景要换贴图 |
| polyhaven_cardboard_box_01 | 纸箱 | https://polyhaven.com/a/cardboard_box_01 | Poly Haven gltf 1k | CC0 | glTF | 16,952 | 0.387×0.342×0.516 m | 1k PBR | 破损件、异常件 | 箱子塌陷变形，不适合做标准件 |
| gso_Shurtape_Gaffers_Tape_Silver_2_x_60_yd | 耗材 | GSO / Fuel | …/Shurtape_Gaffers_Tape_Silver_2_x_60_yd.zip | CC-BY | OBJ | 3,298 | 0.154×0.153×0.051 m | texture.png | 工位上的胶带卷道具 | 有商标 |
| fuel_conveyor_block（Open-RMF，作者 Cole Biesemeyer） | 输送 | https://app.gazebosim.org/Open-RMF/fuel/models/conveyor_block | https://fuel.gazebosim.org/1.0/Open-RMF/models/conveyor_block.zip | CC-BY | GLB | 2,292 | 0.50×0.50×0.50 m | 内嵌 1 张 | 输送机端头/工位块的参考 | 是机架上加一小段皮带，不是可拼接的长输送线 |

### 工厂螺栓分拣

| 名称 | 类别 | 来源页面 | 下载地址 | 许可 | 格式 | 三角面数 | 尺寸 | 贴图 | 推荐用途 | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|
| isaacgym_factory_m12（bolt_m12_tight + nut_m12_tight_subdiv_3x + urdf） | 螺栓/螺母 | https://github.com/isaac-sim/IsaacGymEnvs/tree/main/assets/factory | https://raw.githubusercontent.com/isaac-sim/IsaacGymEnvs/main/assets/factory/mesh/factory_nut_bolt/ | BSD-3（见 factory-acknowledgments.txt：nut/bolt 是 NVIDIA 自己设计的） | OBJ + MTL（另有 URDF） | 螺栓 23,510；螺母 13,504 | 螺栓 0.018×0.018×0.032 m；螺母 0.019×0.022×0.010 m | 无（用金属贴图） | 螺栓分拣主体 | 带真实螺纹，单位是米；螺栓很短（M12 总长 32 mm） |
| isaacgym_factory_m16 | 螺栓/螺母 | 同上 | 同上 | BSD-3 | OBJ | 螺栓 25,672；螺母 15,078 | 螺栓 0.024×0.024×0.041；螺母 0.024×0.028×0.013 m | 无 | 同上 | |
| isaacgym_factory_m20 | 螺栓/螺母 | 同上 | 同上 | BSD-3 | OBJ | 螺栓 36,756；螺母 14,880 | 螺栓 0.030×0.030×0.065；螺母 0.030×0.035×0.016 m | 无 | 同上 | 没有 M24，也没有垫圈。散件一多面数就偏高，视觉上要减面，碰撞用简化体 |
| fuel_Picking_Bin（OpenRobotics，作者 Cole Biesemeyer） | 零件盒 | https://app.gazebosim.org/OpenRobotics/fuel/models/Picking_Bin | https://fuel.gazebosim.org/1.0/OpenRobotics/models/Picking_Bin.zip | CC-BY | GLB | 36 | 8×18×9（SDF 也没有缩放，Gazebo 里会变成 8 m 的盒子；按英寸算约 0.20×0.46×0.23 m） | 内嵌 3 张 | 零件盒占位 | 单位有问题，要自己缩放 |
| polyhaven_industrial_pastic_container | 周转箱 | https://polyhaven.com/a/industrial_pastic_container | Poly Haven gltf 1k | CC0 | glTF | 7,118 | 0.476×0.423(高)×0.631 m | 1k PBR | 蓝色翻盖周转箱，可做零件箱或仓库 tote | 质量好，尺寸真实 |
| polyhaven_plastic_container | 储物箱 | https://polyhaven.com/a/plastic_container | Poly Haven gltf 1k | CC0 | glTF | 4,070 | 0.895×0.430×0.626 m | 1k PBR | 红盖黑色大储物箱 | 家用风格 |
| polyhaven_metal_office_desk | 工作台 | https://polyhaven.com/a/metal_office_desk | Poly Haven gltf 1k | CC0 | glTF | 6,898 | 2.00×0.79(高)×0.95 m | 1k PBR | 钢制桌子，可临时当工作台 | 是办公桌，不是工业工作台 |
| gso_Curver_Storage_Bin_Black_Small | 收纳 | GSO / Fuel | …/Curver_Storage_Bin_Black_Small.zip | CC-BY | OBJ | 86,044 | 0.286×0.193×0.134 m | texture.png | ✗ | 仿藤家居收纳篮，面数高。**不推荐** |
| gso_NUTS_BOLTS | 玩具 | GSO / Fuel | …/NUTS_BOLTS.zip | CC-BY | OBJ | 18,260 | 0.180×0.172×0.125 m | texture.png | ✗ | 是 PlanToys 的儿童木制螺母玩具，不是工业件。**不推荐** |

### 仓库

| 名称 | 类别 | 来源页面 | 下载地址 | 许可 | 格式 | 三角面数 | 尺寸 | 贴图 | 推荐用途 | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|
| fuel_Grey_tote（OpenRobotics，作者 Nate Koenig） | 周转箱 | https://app.gazebosim.org/OpenRobotics/fuel/models/Grey%20tote | https://fuel.gazebosim.org/1.0/OpenRobotics/models/Grey%20tote.zip | CC0 | DAE | 4,972 | 0.679×0.413×0.311 m | 无（纯色） | 仓库 tote 主力 | SDF 里自带合理的盒状碰撞体 |
| fuel_Euro_pallet（OpenRobotics，作者 Gérald Lelong） | 托盘 | https://app.gazebosim.org/OpenRobotics/fuel/models/Euro%20pallet | https://fuel.gazebosim.org/1.0/OpenRobotics/models/Euro%20pallet.zip | CC0 | DAE | 260 | 网格 7.95×12×1.44，SDF 缩放 0.1，实际 0.795×1.20×0.144 m（标准欧标托盘） | 无 | 托盘 | 低模 |
| fuel_Pallet_Rack（OpenRobotics，作者 Cole Biesemeyer） | 货架 | https://app.gazebosim.org/OpenRobotics/fuel/models/Pallet_Rack | https://fuel.gazebosim.org/1.0/OpenRobotics/models/Pallet_Rack.zip | CC-BY | GLB | 624 | 2.64×1.52×3.06（按 SDF 碰撞体判断，高约 3 m） | 内嵌 3 张 | 横梁式托盘货架 | 低模，结构对 |
| aws_ShelfE_01 | 货架 | https://github.com/aws-robotics/aws-robomaker-small-warehouse-world/tree/ros2/models/aws_robomaker_warehouse_ShelfE_01 | raw.githubusercontent.com 按文件下载 | MIT-0 | DAE + PNG | 632 | 3.92×0.88×2.61 m | 4 张 PNG | 带货的货架（背景） | 已恢复原始目录结构 meshes/ + materials/textures/，DAE 里的相对贴图路径能对上 |
| aws_PalletJackB_01 | 搬运 | …/aws_robomaker_warehouse_PalletJackB_01 | 同上 | MIT-0 | DAE + PNG | 1,883 | 1.15×0.53×0.96 m | 2 张 | 手动液压搬运车（背景） | |
| aws_ClutteringA_01 | 货堆 | …/aws_robomaker_warehouse_ClutteringA_01 | 同上 | MIT-0 | DAE + PNG | 292 | 2.15×1.98×1.06 m | 3 张 | 托盘加纸箱堆（背景） | |
| fuel_mp_400（OpenRobotics，Neobotix MP-400） | AMR | https://app.gazebosim.org/OpenRobotics/fuel/models/mp_400 | https://fuel.gazebosim.org/1.0/OpenRobotics/models/mp_400.zip | CC-BY | DAE（车体、4 个轮、SICK 激光） | 车体 8,442 + 轮子共约 5,000 + 激光 38,652 | 单位是 mm，SDF 缩放 0.001，车体约 0.55×0.59×0.38 m | 无 | AMR 底盘 | 激光雷达网格面数高，可以删掉；外形是 Neobotix 的真实产品 |
| fuel_MiRCart（OpenRobotics） | 料车 | https://app.gazebosim.org/OpenRobotics/fuel/models/MiRCart | https://fuel.gazebosim.org/1.0/OpenRobotics/models/MiRCart.zip | CC-BY | OBJ + PNG | 1,062 | 0.83×0.81×0.48 m | MiRCart_Diffuse.png | AMR 牵引的料车 | 不是 AMR 本体 |
| polyhaven_plastic_crate_01 / 02 / 03 | 塑料筐 | https://polyhaven.com/a/plastic_crate_01（02、03 同理） | Poly Haven gltf 1k | CC0 | glTF | 18,320 / 5,840 / 21,740 | 0.30×0.26×0.41 / 0.51×0.25×0.41 / 0.48×0.27×0.27 m | 1k PBR | 镂空塑料筐（牛奶筐风格） | 01 上有虚构品牌 "GALLER"；02 面数最低 |
| polyhaven_steel_frame_shelves_01 | 层架 | https://polyhaven.com/a/steel_frame_shelves_01 | Poly Haven gltf 1k | CC0 | glTF | 4,348 | glTF 里的数值是 10.97×21.4×5.02；官方标称 1.10×2.14×0.50 m，**要乘 0.1** | 1k PBR | 黑钢架木层板货架 | 这个 glTF 的单位是错的 |
| polyhaven_hand_truck | 搬运 | https://polyhaven.com/a/hand_truck | Poly Haven gltf 1k | CC0 | glTF | 13,220 | 0.59×1.40(高)×0.69 m | 1k PBR | 两轮手推车（背景） | 旧红漆风格 |

### 贴图（全部来自 ambientCG，CC0，1K JPG，每套都有 Color/Roughness/NormalGL/NormalDX/Displacement，部分有 AO 或 Metalness）

来源页 `https://ambientcg.com/view?id=<ID>`，下载 `https://ambientcg.com/get?file=<ID>_1K-JPG.zip`。

| 名称 | 类别 | 来源页面 | 下载地址 | 许可 | 格式 | 三角面数 | 尺寸 | 贴图 | 推荐用途 | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|
| Tiles107 | 地面 | ambientcg.com/view?id=Tiles107 | Tiles107_1K-JPG.zip | CC0 | JPG | – | 1024² | Color/Rough/Normal/Disp/AO | **便利店卖场地面**（白色方砖，灰色细缝） | 推荐 |
| Tiles043 | 地面 | …Tiles043 | Tiles043_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上 | 白底灰点水磨石（备选） | 仓库现在用的是 Poly Haven terrazzo_tiles，风格接近 |
| Cardboard004 | 纸箱 | …Cardboard004 | Cardboard004_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上 | 干净的牛皮纸板，用在纸箱上 | 推荐 |
| Cardboard001 | 纸箱 | …Cardboard001 | Cardboard001_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上 | ✗ | 大片面纸剥落，露出瓦楞，太破 |
| Paper005 | 纸 | …Paper005 | Paper005_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上 | 素色牛皮纸（纸袋、面单底色） | |
| Metal038 | 金属 | …Metal038 | Metal038_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上 | 深灰钢，用在螺栓和工作台面 | 仓库里已有 Metal009 拉丝钢 |
| PaintedMetal003 | 漆面金属 | …PaintedMetal003 | PaintedMetal003_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上 | ✗（新工作台） | 蓝漆剥落严重，只适合老旧设备 |
| PaintedMetal001 | 漆面金属 | …PaintedMetal001 | PaintedMetal001_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上 | 黄色护栏/立柱（旧） | 划痕很重 |
| Plastic015A | 塑料 | …Plastic015A | Plastic015A_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上 | 蓝色零件盒、周转箱 | |
| Rubber004 | 橡胶 | …Rubber004 | Rubber004_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上 | 输送带表面 | 深黑色 |
| Foil003 | 箔 | …Foil003 | Foil003_1K-JPG.zip | CC0 | JPG | – | 1024² | 同上（另有 Metalness） | 只拿法线贴图给 PE 快递袋做褶皱 | 颜色贴图是平灰，不能直接用 |

## 最有用的前 10 个

1. **IsaacGymEnvs Factory 螺栓和螺母 M12/M16/M20**（BSD-3）：带真实螺纹的公制件，单位是米，有 URDF 可参考。螺栓分拣场景直接能用；视觉网格需要减面，碰撞用凸包或简化体。
2. **Fuel Grey tote**（CC0）：0.68×0.41×0.31 m 的仓库周转箱，已经带盒状碰撞体。
3. **Fuel Cardboard box**（CC0）：32 个面加一张纸箱贴图，按尺寸缩放后能批量生成包裹；配 ambientCG Cardboard004 可以换外观。
4. **Objaverse 低模黑色收银机 87562962**（CC-BY）：200 个面，有屏幕、键盘、钱箱，是收银台 POS 最省事的选择。想要更像现代 POS（双屏），就用 numiteg 那个 44k 面的模型减面。
5. **Objaverse 纸杯 + 独立杯盖 8bafbca3**（CC-BY）：杯和盖分开，能直接做咖啡区的拿杯、盖盖子；要缩放约 0.001。
6. **GSO 零食和口香糖**（Wrigley Orbit 18 盒装、Butterfinger 单条、Little Debbie 纸盒，CC-BY）：真实扫描，尺寸可信，面数 2.6k–6.5k，适合收银台旁的小件。
7. **Fuel Euro pallet**（CC0）：标准 0.8×1.2 m 托盘，260 个面。
8. **Fuel Pallet_Rack**（CC-BY）加 **AWS ShelfE_01**（MIT-0）：横梁式货架；AWS 那个自带货物，可以做背景。
9. **Fuel mp_400**（CC-BY）：AMR 底盘（Neobotix MP-400 外形），删掉激光雷达网格后很轻。
10. **ambientCG 贴图组**：Tiles107（卖场地面）、Cardboard004、Metal038、Plastic015A、Rubber004；再加 **Poly Haven industrial_pastic_container**（CC0 蓝色翻盖箱，可做零件箱或 tote）。

## 找不到合适现成资产、要程序化建模的东西

- **收银台**：柜体、台面、内嵌钱箱（抽屉要能动，单独做关节）、**小票打印机**、**扫码枪**（手持枪和平台式各一个）、**独立客显**。现成的收银机模型都是整机一体，拆不开。
- **便利店自助咖啡机**（大型落地或台式商用机）、**热食柜**（玻璃柜、加热灯、层板）。找到的只有家用滴滤机和胶囊机。
- **日式塑料购物篮**（带两个提手、网格侧壁）：GSO 和 Objaverse 里只有藤编篮。
- **Gondola 货架**：白色背板、斜层板、价签条、挂钩。现成的都是仓储或家居层架。
- **快递面单贴图**：条码、二维码、地址块，用 Pillow 按序号生成，可以和标注对得上。**PE 快递袋**：软体，用 MuJoCo flex 或分片刚体；褶皱可以借 Foil003 的法线贴图。
- **输送带**：皮带用薄 box 加 Rubber004，滚筒和机架用基本体；conveyor_block 只能当外形参考。
- **M24 螺栓、各规格平垫圈和弹簧垫圈**：Factory 只有到 M20，而且螺栓都很短。M24 和长螺栓、垫圈建议按 ISO 4017/4032/7089 的参数程序化生成（六角头、圆柱，螺纹用视觉贴图或简化）。
- **工业工作台**（钢架、带挡边的台面）和**斜口零件盒**（Akro-Mils 那种）：Picking_Bin 的单位不对，又太粗，不如自己做。
- **潜伏顶升式 AMR**（Geek+ 或快仓风格，如果场景要的是"货到人"）：mp_400 外形是通用底盘。

## 许可上要注意的

- **CC-BY 一定要署名**：GSO（Google LLC 2020）；Fuel 上的 Picking_Bin、Pallet_Rack、mp_400、MiRCart、conveyor_block（OpenRobotics / Open-RMF，作者见各自的 model.config）；所有 Objaverse 模型（作者是 Sketchfab 用户 wasabicats、numiteg、YongG、camusic、jashmcirwin、maxdragon、Dami3d、Duppy）。发布时要附一个 ATTRIBUTION 清单。
- **Objaverse 的许可是 2023 年 Objaverse 1.0 抓取时的快照。** 今天选中的 8 个 Sketchfab 页面都还在（oEmbed 缩略图都拿到了），但作者以后可能改许可或删掉模型，发布前再核对一次页面。Sketchfab 原站下载要登录，这次走的是 Hugging Face 上的 Objaverse 镜像，不用登录。
- **GSO 包装上是真实商标**（Wrigley/Orbit、Nestlé Butterfinger、Little Debbie、Shurtape）。CC-BY 只管扫描数据的版权，不管商标。研究用一般没问题；如果想更像日本或中国的便利店，同时避开品牌问题，建议换成无品牌贴图。
- Poly Haven cigarette_pack 是香烟包装（品牌是虚构的），不建议出现在公开的 benchmark 画面里，只借它的几何形状。
- **排除的**：Fuel 上 MovAi 的 Tugbot、shelf、pallet、Warehouse 是 CC-BY-NC-ND 或 CC-BY-NC。ND 不允许修改，所以没下载。
- BSD-3（Factory 螺栓）：再分发时要带上 LICENSE.txt，文件夹里已经放了一份。MIT-0（AWS）和 CC0 没有署名要求。

## 查过但没用上的来源

- **Kenney**（CC0）：kenney.nl 对 curl 返回 403，没法自动下载，需要用浏览器手动下。
- **Quaternius**（CC0）：下载走 Google Drive 或 itch.io，这次没试。
- **BEHAVIOR 资产**：要先签许可协议，资产是加密分发的，没碰。
- **RoboCasa**：对象来自 Objaverse 子集，托管在 Box 上，这次直接查的 Objaverse 源。
- **YCB**：和这几个场景关系不大，没下载。
- **Sketchfab API**：查许可时被限流（429），后来改成读 Objaverse 在 Hugging Face 上的 metadata 分片拿许可。
