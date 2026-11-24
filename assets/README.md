# 药店素材

`pharmacy/` 收录十二种独立包装、一节货架、开孔折柄手篮和带水磨石饰面的房间。每件素材的 `model.xml` 可用 MuJoCo 单独编译。精细 OBJ 和材质在 group 2，group 3 的透明盒子负责碰撞和质量。场景可多次放置相同模型，复用同一份网格和贴图。

`meta.yaml` 给出以米计的 XYZ 外包尺寸、质量、原点、摩擦三元组（滑动、扭转、滚动）、尺寸和质量的取值依据及文件 SHA-256。药盒以几何中心为原点，正面朝 −X。星苓胶囊的两个规格共用品牌和版式。货架以正面底边中心为原点，深度从 0 向 +X 延伸。篮子的元数据给出相对于几何中心的内腔上下界。价格条是原创建模的商店陈列装饰。

自制模型、包装和图案按 CC0-1.0 分发。地面使用来自 Poly Haven 的 Terrazzo Tiles，原图、作者、授权和哈希在 [第三方来源](third_party/terrazzo_tiles/source.yaml)。制图时将漫反射调为暖象牙色，保留材质的粗糙度和法线。机器人使用自己的[模型来源](robots/galbot_one_golf/robot.yaml)。

## 复做与验收

1. 本地运行 `python assets/build/generate.py` 重建模型及贴图。需要 Pillow、PyYAML 和 NumPy。默认使用 Windows 的微软雅黑绘制字形。其他平台可用 `RRL_FONT`、`RRL_FONT_BOLD` 指向有简体中文字形的字体。分发内容仅含已栅格化的印刷面。
2. 在有 MuJoCo 4 和 Filament/Vulkan 的节点，运行 `python -m rrl.assets.check`，逐件重新生成 `check.json` 和 `thumbnail.png`。工具在平面上方 10 cm 松开模型。在 1.75 s 试验的最后 0.25 s 内，要求持续接触地面，线速度低于 1 mm/s、角速度低于 0.01 rad/s、垂直抖动小于 0.1 mm、穿透小于 0.5 mm。视图和碰撞包围盒从编译后的几何分别量取，逐轴容差 0.3 mm。货架和房间在此检查中也作为自由刚体测试，任务中设为固定。
3. 将节点的缩略图拉回本地，运行 `python assets/build/contact_sheet.py` 生成 [全套药盒审看图](../out/S1b/review/cartons.png)。缩略图为两倍分辨率采样的 Filament 图像，各药盒的原始镜头保存在各自目录。
