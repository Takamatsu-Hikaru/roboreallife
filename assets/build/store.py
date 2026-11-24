"""Convenience-store restock library: PET beverages, a walk-in cooler lane rack and a stock cart.

Run on a node with Pillow, PyYAML, NumPy and a CJK font (RRL_FONT / RRL_FONT_BOLD):
    python assets/build/store.py
Everything is original and distributed as CC0-1.0; brands are fictional.
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from cartons import font
from common import ASSETS, Asset

STORE = ASSETS / "store"

# A 500 ml PET bottle: 65 mm body, 205 mm tall. 500 g of drink + ~22 g bottle, cap and label.
BOTTLE_D, BOTTLE_H, BOTTLE_KG = .065, .205, .522
# (radius, z from the base) for the visible PET shell; the label band is drawn separately.
PROFILE = [(0, 0), (.0262, 0), (.0300, .004), (.0325, .012), (.0325, .128), (.0318, .138),
           (.0262, .160), (.0185, .176), (.0140, .184), (.0140, .190)]
LABEL_Z = (.040, .126)

# key, brand, product, flavour line, liquid rgb, cap rgb, label background, accent, ink
DRINKS = [
    ("drink_01", "岩茶坊", "乌龙茶", "炭焙 · 微糖", (.62, .36, .10), (.36, .20, .10), "#f3e6cf", "#8a3b12", "#3b1d0c"),
    ("drink_02", "岩茶坊", "乌龙茶", "无糖 · 0 卡", (.60, .37, .13), (.15, .15, .15), "#e9eef0", "#1f2a33", "#1a1a1a"),
    ("drink_03", "清泉山", "饮用天然水", "弱碱 · 低钠", (.86, .93, .97), (.16, .42, .78), "#ffffff", "#1d6fc0", "#0e3c6b"),
    ("drink_04", "茗叶集", "茉莉绿茶", "清香 · 低糖", (.80, .82, .46), (.20, .55, .25), "#eef5df", "#3b8a3a", "#20461d"),
    ("drink_05", "柑橘园", "橙汁饮料", "果汁含量 ≥10%", (.98, .58, .10), (.95, .48, .05), "#fff2d6", "#ee7a12", "#6b2f00"),
    ("drink_06", "动能", "电解质水", "柠檬味 · 补水", (.82, .92, .98), (.95, .95, .95), "#dff1fb", "#16a3d9", "#0b4561"),
]


def label(key, brand, product, flavour, bg, accent, ink):
    """1024 x 256 wrap-around label; the front panel is centred at u = 0.5 (local -X)."""
    w, h = 1024, 256
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, 22), fill=accent)
    d.rectangle((0, h-22, w, h), fill=accent)
    # Front panel (centre third): brand, product, flavour, volume.
    cx = w // 2
    d.rounded_rectangle((cx-170, 34, cx+170, 222), radius=18, outline=accent, width=4)
    d.text((cx, 62), brand, font=font(42, True), fill=accent, anchor="mm")
    d.text((cx, 124), product, font=font(54, True), fill=ink, anchor="mm")
    d.text((cx, 176), flavour, font=font(26), fill=ink, anchor="mm")
    d.text((cx, 208), "500ml", font=font(22, True), fill=accent, anchor="mm")
    # Back panel: ingredients block and a bar code, as on real labels.
    for i, line in enumerate(["配料：水、" + product[:2] + "、食品添加剂", "保质期：12 个月", "贮存：避光阴凉处"]):
        d.text((60, 70 + 34*i), line, font=font(20), fill=ink, anchor="lt")
    x = w - 260
    for i in range(46):
        if (i * 7 + len(key)) % 3:
            d.rectangle((x + i*4, 90, x + i*4 + (2 if i % 2 else 1), 170), fill="#111111")
    d.text((x + 92, 186), "69" + key[-2:] + "0420" + key[-1] * 4, font=font(18), fill="#111111", anchor="mm")
    img = img.filter(ImageFilter.SMOOTH)
    img.save(STORE / key / "label.png", optimize=True)


def drink(row):
    key, brand, product, flavour, liquid, cap, bg, accent, ink = row
    a = Asset(key, (BOTTLE_D, BOTTLE_D, BOTTLE_H), BOTTLE_KG, (.55, .02, .0001),
              "500 ml 聚酯瓶装饮料的设计标称尺寸；质量 = 500 g 饮料 + 约 22 g 瓶身、瓶盖、标签的工程估计，非商品实测。",
              library=STORE, friction_basis="PET 瓶身与标签膜采用统一设计接触参数，未经实测标定。接触维度 4（含扭转摩擦 0.02 米），夹持时瓶子不会绕手指连线自由转动。",
              brand=brand, product=product, pack=f"{flavour} 500ml", origin="geometric centre",
              front_normal=[-1, 0, 0], up_axis=[0, 0, 1])
    label(key, brand, product, flavour, bg, accent, ink)
    z0 = -BOTTLE_H / 2
    a.material("pet", liquid, rough=.12, specular=".8")
    a.material("cap", cap, rough=.35)
    a.material("label", (1, 1, 1), rough=.42, texture="label.png")
    a.mesh["pet"].lathe([(r, z0+z) for r, z in PROFILE], n=48)
    # Label band slightly proud of the PET. The lathe starts at +X, so u = 0.5 (front panel) faces -X.
    a.mesh["label"].lathe([(.03264, z0+LABEL_Z[0]), (.03264, z0+LABEL_Z[1])], n=48)
    # Ribbed cap.
    a.mesh["cap"].lathe([(.0150, z0+.188), (.0152, z0+.191), (.0152, z0+.203), (.0140, z0+.205), (0, z0+.205)], n=32)
    a.collision("body", (0, 0, 0), (BOTTLE_D, BOTTLE_D, BOTTLE_H), 1, shape="cylinder", condim=4)
    a.save()


# Lane rack seen from the stocking aisle behind a walk-in cooler.
RACK_W, RACK_D, RACK_H = .64, .52, 1.70
LEVELS = [.30, .70, 1.10, 1.50]
LANES = 6
LANE_W = .095
DIVIDER_H = .058


def rack():
    a = Asset("cooler_rack", (RACK_D, RACK_W, RACK_H), 38., (.35, .004, .0001),
              "设计标称冷库补货货架（单节，六货道四层）；镀铬钢丝层架与塑料货道隔板总成估重。",
              library=STORE, origin="centre of the stocking-side bottom edge; lanes run along +X toward the doors",
              shelf_surface_heights_m=LEVELS, lane_width_m=LANE_W, lane_count=LANES, divider_height_m=DIVIDER_H,
              lane_centres_y_m=[round((i - (LANES-1)/2) * LANE_W, 4) for i in range(LANES)],
              friction_basis="镀铬钢丝层板与塑料隔板的设计接触参数（低摩擦以便瓶子顺滑推入），未经实测。")
    a.material("chrome", (.80, .82, .84), rough=.22, metal=.85)
    a.material("post", (.70, .72, .74), rough=.30, metal=.70)
    a.material("guide", (.12, .13, .14), rough=.55)
    a.material("stop", (.85, .86, .88), rough=.40, metal=.20)
    for sy in (-1, 1):
        for x in (.015, RACK_D - .015):
            a.mesh["post"].box((x, sy*(RACK_W/2 - .015), RACK_H/2), (.03, .03, RACK_H))
        a.collision(f"post_{int(sy > 0)}", (RACK_D/2, sy*(RACK_W/2 - .015), RACK_H/2), (RACK_D, .03, RACK_H), 2)
    for i, top in enumerate(LEVELS):
        # Wire deck: chrome rods along X on a plate collider.
        for y in np.arange(-RACK_W/2 + .03, RACK_W/2 - .029, .016):
            a.mesh["chrome"].tube((.005, y, top - .003), (RACK_D - .005, y, top - .003), .0026, n=8)
        for x in (.01, RACK_D/2, RACK_D - .01):
            a.mesh["chrome"].tube((x, -RACK_W/2 + .02, top - .009), (x, RACK_W/2 - .02, top - .009), .004, n=8)
        a.collision(f"deck_{i}", (RACK_D/2, 0, top - .006), (RACK_D, RACK_W - .06, .012), 4)
        # Lane guides: thin black dividers between lanes, plus a stop rail on the door side.
        for j in range(LANES + 1):
            y = (j - LANES/2) * LANE_W
            a.mesh["guide"].box((RACK_D/2, y, top + DIVIDER_H/2), (RACK_D - .02, .004, DIVIDER_H))
            a.collision(f"divider_{i}_{j}", (RACK_D/2, y, top + DIVIDER_H/2), (RACK_D - .02, .004, DIVIDER_H), .15)
        a.mesh["stop"].box((RACK_D - .008, 0, top + .035), (.012, RACK_W - .06, .07))
        a.collision(f"stop_{i}", (RACK_D - .008, 0, top + .035), (.012, RACK_W - .06, .07), .3)
    a.save()


CART_TOP = .70


def cart():
    # Open frame: four legs, a lower shelf and the top tray. Visual and collision envelopes agree:
    # 0.40 x 0.52 m footprint (casters), 0.71 m to the tray lip.
    a = Asset("stock_cart", (.40, .52, .71), 18., (.60, .005, .0001),
              "设计标称不锈钢补货推车（单层托盘 + 底层搁板），上层为防滑托盘。", library=STORE, origin="floor centre",
              top_height_m=CART_TOP, tray_inner_m=[.38, .48])
    a.material("steel", (.74, .76, .78), rough=.28, metal=.80)
    a.material("tray", (.20, .32, .52), rough=.70)
    a.material("wheel", (.08, .08, .08), rough=.80)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.mesh["steel"].tube((sx*.185, sy*.235, .07), (sx*.185, sy*.235, CART_TOP - .02), .011, n=10)
            a.collision(f"leg_{int(sx > 0)}{int(sy > 0)}", (sx*.185, sy*.235, .385), (.022, .022, .63), .5)
            a.mesh["wheel"].box((sx*.185, sy*.235, .035), (.03, .05, .07))
            a.collision(f"caster_{int(sx > 0)}{int(sy > 0)}", (sx*.185, sy*.235, .035), (.03, .05, .07), .2)
    a.mesh["steel"].box((0, 0, .20), (.40, .50, .012))
    a.collision("shelf", (0, 0, .20), (.40, .50, .012), 2)
    a.mesh["steel"].box((0, 0, CART_TOP - .02), (.40, .52, .012))
    a.mesh["tray"].box((0, 0, CART_TOP - .007), (.40, .52, .014))
    a.collision("top", (0, 0, CART_TOP - .01), (.40, .52, .02), 4)
    # Low lip so bottles stand free for a horizontal grasp from the stocking side.
    for sy in (-1, 1):
        a.mesh["tray"].box((0, sy*.255, CART_TOP + .005), (.40, .01, .01))
        a.collision(f"lip_{int(sy > 0)}", (0, sy*.255, CART_TOP + .005), (.40, .01, .01), .2)
    a.save()


if __name__ == "__main__":
    for row in DRINKS:
        (STORE / row[0]).mkdir(parents=True, exist_ok=True)
        drink(row)
    rack()
    cart()
    (STORE / "LICENSE").write_text("Procedural models, labels and textures in this folder: CC0-1.0. Brands are fictional.\n",
                                   encoding="utf-8")
