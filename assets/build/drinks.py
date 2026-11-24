"""Build the v1 PET range. Run from the repo root on Moore.

    python assets/build/drinks.py
    PYTHONPATH=. python assets/build/drinks.py --review
"""

import argparse
from dataclasses import dataclass, replace
from math import cos, pi, sin
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw

from cartons import font
from common import ASSETS, Asset, nums


LIBRARY = ASSETS / "drinks"
REVIEW = ASSETS.parent / "out/review/drinks_v1"
SIZE = (.065, .065, .205)
MASS = .52
LABEL_LOW, LABEL_HIGH, LABEL_RADIUS = 54, 134, 31
MEASUREMENT = "500 mL 聚酯瓶装饮料，尺寸和质量采用设计标称值。"
FRICTION = "PET 瓶身和标签膜采用与 v0 相同的设计摩擦参数和 4 维接触。"


@dataclass(frozen=True)
class Drink:
    brand: str
    product: str
    variant: str
    shape: str
    motif: str
    liquid: tuple[float, float, float]
    cap: tuple[float, float, float]
    paper: str
    ink: str
    accent: str
    group: str | None = None
    mark: str | None = None
    liquid_opacity: float = 1.


OOLONG = Drink("澄棱记", "焙香乌龙", "微糖", "square_shoulder", "leaf",
               (.52, .22, .035), (.14, .22, .16), "#dce5c9", "#213b30", "#4d7056", "A", "#d47b31")
JUICE = Drink("茸果笺", "果汁饮料", "黄桃味", "round", "fruit",
              (.79, .40, .12), (.79, .31, .20), "#ffe6bb", "#60322c", "#a44b38", "B", "#e99537")

DRINKS = (
    Drink("杉屿笺", "茉莉绿茶", "清香绿茶", "round", "leaf",
          (.68, .73, .29), (.29, .47, .10), "#e8ecaa", "#264422", "#608237"),
    OOLONG,
    replace(OOLONG, variant="无糖", mark="#799681"),
    Drink("禾岬集", "烘焙麦茶", "焙麦原味", "round", "grain",
          (.48, .19, .042), (.69, .28, .08), "#ffcd6c", "#482709", "#985120"),
    Drink("砾汀序", "饮用矿泉水", "静水", "round", "water",
          (.67, .81, .94), (.04, .26, .66), "#eaf4ff", "#132e66", "#366fd2", liquid_opacity=.24),
    Drink("雾泷集", "含气矿泉水", "原味气泡", "square_shoulder", "water",
          (.76, .89, .92), (.09, .31, .29), "#125352", "#edf8ee", "#83d3bf", liquid_opacity=.29),
    JUICE,
    replace(JUICE, variant="杏子味", mark="#e46c49"),
    Drink("橘穗屿", "橙汁饮料", "甜橙味", "square_shoulder", "citrus",
          (.94, .39, .035), (.94, .42, .025), "#fa743a", "#41221c", "#fff6d7"),
    Drink("弧跃汀", "电解质饮料", "青柠味", "round", "wave",
          (.66, .81, .49), (.54, .76, .09), "#dff45c", "#20353b", "#3e7664"),
    Drink("霁阶集", "电解质饮料", "海盐西柚味", "square_shoulder", "wave",
          (.84, .45, .59), (.40, .19, .55), "#ecd8ff", "#461d66", "#874bc5"),
    Drink("焙时岬", "冷萃黑咖啡", "黑咖啡", "square_shoulder", "bean",
          (.13, .055, .025), (.21, .17, .15), "#432b28", "#fff2d9", "#d6a987"),
)


def artwork(draw, drink):
    """Draw an original ingredient or category illustration under the variant line."""
    color = drink.accent
    if drink.motif == "leaf":
        draw.line((473, 377, 635, 312), fill=color, width=4)
        for x, y in ((495, 365), (539, 346), (583, 328)):
            draw.polygon(((x, y), (x-26, y-10), (x-33, y-28), (x-10, y-21)), fill=color)
            draw.polygon(((x, y), (x+27, y+6), (x+46, y-10), (x+17, y-12)), fill=color)
    elif drink.motif == "grain":
        for x, y in ((508, 358), (557, 331), (606, 353)):
            draw.line((x-18, 394, x+8, y-12), fill=color, width=4)
            for i in range(3):
                u, v = x-3*i, y+11*i
                draw.ellipse((u-16, v-10, u, v+3), fill=color)
                draw.ellipse((u+2, v, u+17, v+12), fill=color)
    elif drink.motif == "water":
        for i in range(4):
            draw.arc((450+i*16, 295+i*10, 670-i*16, 377-i*4), 5, 175, fill=color, width=4)
        for x, y, r in ((520, 344, 5), (568, 326, 8), (595, 345, 4)):
            draw.ellipse((x-r, y-r, x+r, y+r), outline=color, width=3)
    elif drink.motif == "fruit":
        draw.ellipse((526, 315, 594, 383), fill=drink.mark, outline=color, width=3)
        draw.arc((543, 320, 581, 378), 80, 264, fill=color, width=3)
        draw.polygon(((550, 317), (562, 301), (586, 302), (568, 312)), fill=color)
    elif drink.motif == "citrus":
        draw.ellipse((519, 310, 601, 391), outline=color, width=5)
        for k in range(8):
            theta = pi * k / 4
            draw.line((560+8*cos(theta), 351+8*sin(theta), 560+33*cos(theta), 351+33*sin(theta)),
                      fill=color, width=4)
    elif drink.motif == "wave":
        for i in range(3):
            y = 340 + 15*i
            draw.line((460, y+5, 521, y+5, 546, y-11, 589, y-11, 617, y+5, 660, y+5),
                      fill=color, width=4, joint="curve")
    elif drink.motif == "bean":
        for x, y in ((512, 335), (556, 320), (600, 342)):
            draw.ellipse((x-17, y, x+17, y+47), outline=color, width=4)
            draw.arc((x-13, y+3, x+12, y+38), 278, 85, fill=color, width=3)


def make_label(path, drink):
    # U=.5 (the centre of the printed label) faces -X; the seam runs up the back.
    image = Image.new("RGB", (1120, 448), drink.paper)
    draw = ImageDraw.Draw(image)
    for y, h in ((0, 14), (24, 2), (421, 2), (434, 14)):
        draw.rectangle((0, y, 1119, y+h-1), fill=drink.accent)
    draw.text((560, 77), drink.brand, font=font(47, True), fill=drink.accent, anchor="mm")
    draw.line((452, 112, 668, 112), fill=drink.accent, width=2)
    draw.text((560, 158), drink.product, font=font(min(76, 340//len(drink.product)), True),
              fill=drink.ink, anchor="mm")
    draw.rounded_rectangle((407, 209, 713, 292), radius=18, outline=drink.accent, width=3)
    draw.text((548 if drink.group == "A" else 560, 249), drink.variant,
              font=font(min(82, 285//len(drink.variant)), True), fill=drink.ink, anchor="mm")
    if drink.group == "A":
        draw.rounded_rectangle((647, 230, 688, 267), radius=4, fill=drink.mark)
    artwork(draw, drink)
    draw.text((560, 401), "500 mL", font=font(26, True), fill=drink.ink, anchor="mm")

    # Identical back panels within a lookalike group, including the printed inventory marks.
    draw.text((58, 115), drink.brand, font=font(33, True), fill=drink.ink)
    draw.text((58, 163), "净含量 500 mL\n置于阴凉干燥处\n开盖后请冷藏",
              font=font(25), fill=drink.ink, spacing=10)
    draw.line((58, 304, 304, 304), fill=drink.accent, width=3)
    draw.text((58, 318), "饮品系列 · 500", font=font(23), fill=drink.ink)
    draw.rectangle((848, 181, 1056, 301), fill="#fffcf3")
    for i in range(36):
        if (i * 11 + i//4) % 5 < 3:
            x = 866 + 5*i
            draw.rectangle((x, 197, x+1+i%3, 268), fill="#222222")
    draw.text((952, 284), "RRL 500", font=font(17), fill="#222222", anchor="mm")
    image.save(path, optimize=True)


# Radii and heights in mm. A flat annular heel surrounds a shallow recessed base.
HEEL = [(0, 2.8), (19, 2.8), (22, 2.0), (25, .5), (26.5, 0), (29.4, 0),
        (30.8, .7), (31.8, 2.7), (32.4, 6), (32.5, 10), (32.5, 14)]
GRIP = [(32.4, 19), (31.3, 21), (31.0, 22.6), (31.3, 24.2), (32.4, 26),
        (32.5, 29), (31.2, 31), (30.9, 32.6), (31.2, 34.2), (32.4, 36),
        (32.5, 39), (31.2, 41), (30.9, 42.6), (31.2, 44.2), (32.3, 46),
        (32.45, 49), (32, 51.5), (LABEL_RADIUS, LABEL_LOW), (LABEL_RADIUS, LABEL_HIGH)]
SHOULDERS = {
    "round": [(31.15, 136), (31.05, 139), (30.6, 143), (29.65, 148), (27.9, 154),
              (25.45, 160), (22.45, 166), (19.1, 171), (16.25, 175), (14.25, 179)],
    "square_shoulder": [(31.4, 136), (32, 139), (32, 143), (31.5, 147), (30.5, 151),
                        (28.8, 155), (25.6, 159), (21.3, 163), (17.6, 169), (14.45, 176),
                        (14.05, 179)],
}
NECK = [(13.65, 182), (13.55, 185), (13.55, 190.4), (13.8, 192.1), (0, 192.1)]
CAP = [(0, 189.8), (14.8, 189.8), (15.7, 190.5), (16, 191.6), (16, 193),
       (16, 201.9), (15.9, 203.2), (15.25, 204.4), (14.35, 205), (0, 205)]
SEAL = [(0, 184.8), (14.9, 184.8), (15.5, 185.45), (15.5, 188.15),
        (14.95, 188.8), (0, 188.8)]


def surface(mesh, profile, *, shape="round", fluted=False, radial_limit=32.5):
    """Indexed outward rings with a UV seam at +X and non-degenerate end fans."""
    segments = 96
    rings = []
    low, high = profile[0][1], profile[-1][1]
    for radius, z in profile:
        start = len(mesh.vertices)+1
        v = (z-low)/(high-low)
        power = 2
        if shape == "square_shoulder":
            power = np.interp(z, (134, 146, 154, 161, 172, 180), (2, 2.5, 4.2, 4.2, 2.8, 2))
        # Keep the diagonal within the circular collider as the cross-section squares off.
        radius = min(radius, radial_limit / 2**(.5-1/power))
        rings.append((start, radius != 0))
        if radius == 0:
            mesh.vertices.append((0, 0, (z-102.5)*.001))
            mesh.uvs.append((.5, v))
            continue
        for k in range(segments+1):
            theta = 2*pi*(k % segments)/segments
            x, y = cos(theta), sin(theta)
            r = radius / (abs(x)**power + abs(y)**power)**(1/power)
            if fluted and 193 <= z <= 201.9:
                # Twenty-four vertical ridges between the smooth bevels.
                r += (.08, .54, .54, .08)[k % 4]
            mesh.vertices.append((r*x*.001, r*y*.001, (z-102.5)*.001))
            mesh.uvs.append((k/segments, v))
    for (a, a_ring), (b, b_ring) in zip(rings, rings[1:]):
        for k in range(segments):
            if a_ring and b_ring:
                mesh.faces.extend(((a+k, a+k+1, b+k+1), (a+k, b+k+1, b+k)))
            elif b_ring:
                mesh.faces.append((a, b+k+1, b+k))
            else:
                mesh.faces.append((a+k, a+k+1, b))


def asset_id(index):
    return f"drink_v1_{index:02d}"


def build():
    for index, drink in enumerate(DRINKS, 1):
        asset = Asset(asset_id(index), SIZE, MASS, (.55, .02, .0001), MEASUREMENT,
                      library=LIBRARY, friction_basis=FRICTION, brand=drink.brand,
                      product=drink.product, pack=f"{drink.variant} 500mL", origin="geometric centre",
                      front_normal=[-1, 0, 0], up_axis=[0, 0, 1], lookalike_group=drink.group,
                      bottle_shape=drink.shape)
        make_label(asset.folder / "label.png", drink)
        asset.material("liquid", drink.liquid, rough=.24, specular=".35")
        asset.defs[-1].set("rgba", nums((*drink.liquid, drink.liquid_opacity)))
        asset.material("pet", (.93, .98, 1.), rough=.13, specular=".8")
        asset.defs[-1].set("rgba", ".93 .98 1 .18")
        asset.material("cap", drink.cap, rough=.34)
        asset.material("label", (1, 1, 1), rough=.53, texture="label.png")
        profile = HEEL + GRIP + SHOULDERS[drink.shape] + NECK
        surface(asset.mesh["pet"], profile, shape=drink.shape)
        liquid = [(0, 4.4), (24, 4.4)] + [(r-.9, z) for r, z in profile if 6 <= z <= 172]
        surface(asset.mesh["liquid"], liquid + [(0, liquid[-1][1])], shape=drink.shape, radial_limit=31.6)
        surface(asset.mesh["cap"], CAP, fluted=True)
        surface(asset.mesh["cap"], SEAL)
        surface(asset.mesh["label"], [(LABEL_RADIUS+.14, LABEL_LOW), (LABEL_RADIUS+.14, LABEL_HIGH)])
        asset.collision("body", (0, 0, 0), SIZE, 1, shape="cylinder", condim=4)
        asset.save()


def make_review():
    import mujoco

    from rrl.assets.library import AssetLibrary
    from rrl.sim.render import Renderer

    root = ET.Element("mujoco")
    ET.SubElement(root, "statistic", extent=".9")
    world = ET.SubElement(root, "worldbody")
    ET.SubElement(world, "geom", type="plane", size="0 0 .01", rgba=".48 .51 .51 1")
    ET.SubElement(world, "geom", type="box", pos=".58 -4.2 .7", size=".025 6 .7", rgba=".38 .44 .45 1")
    ET.SubElement(world, "light", dir="1 .38 -.83", directional="true", diffuse=".92 .92 .92")
    ET.SubElement(world, "light", dir="-.25 -.7 -.5", directional="true", diffuse=".61 .61 .61",
                  castshadow="false")
    library = AssetLibrary(LIBRARY)
    cameras = {}

    def camera(name, y, distance, fovy, width, height):
        ET.SubElement(world, "camera", name=name, pos=nums((-distance, y, SIZE[2]/2)),
                      xyaxes="0 -1 0 0 0 1", fovy=str(fovy))
        cameras[name] = dict(width=width, height=height)

    for index, _ in enumerate(DRINKS, 1):
        key = asset_id(index)
        y = -.45*index
        library.place(root, key, key, pos=(0, y, SIZE[2]/2))
        camera(key, y, .46, 34, 210, 426)
    for group, y in (("A", -6.6), ("B", -8.0)):
        members = [asset_id(i) for i, drink in enumerate(DRINKS, 1) if drink.group == group]
        for key, offset in zip(members, (.047, -.047), strict=True):
            library.place(root, key, f"pair_{key}", pos=(0, y+offset, SIZE[2]/2))
        camera(f"close_{group}", y, .48, 34, 640, 500)
        # v0 head: 640x480, fovy 68; .85 m projects bottles at the visible ~85 px scale.
        camera(f"head_{group}", y, .85, 68, 640, 480)

    model = mujoco.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    env = SimpleNamespace(model=model, data=data, scene=dict(render_mode="fast", cameras=cameras))
    renderer = Renderer(env, backend="filament")
    REVIEW.mkdir(parents=True, exist_ok=True)

    def render(name):
        return Image.fromarray(renderer.render(name))

    try:
        sheet = Image.new("RGB", (12*210+48, 560), "#f4f1e9")
        draw = ImageDraw.Draw(sheet)
        draw.text((24, 20), "便利店 PET 饮料", font=font(38, True), fill="#202b2b")
        draw.text((sheet.width-24, 34), "500 mL  /  正面", font=font(23), fill="#475859", anchor="rt")
        for index, drink in enumerate(DRINKS, 1):
            x = 24 + (index-1)*210
            sheet.paste(render(asset_id(index)), (x, 73))
            draw.text((x+105, 516), f"{drink.brand} · {drink.product}", font=font(16, True),
                      fill="#202b2b", anchor="mm")
            draw.text((x+105, 541), drink.variant, font=font(17), fill="#475859", anchor="mm")
        sheet.save(REVIEW / "sheet.png")
        for group in ("A", "B"):
            page = Image.new("RGB", (688, 1102), "#f4f1e9")
            draw = ImageDraw.Draw(page)
            draw.text((24, 17), f"相似款 {group}  /  正面近景", font=font(29, True), fill="#202b2b")
            page.paste(render(f"close_{group}"), (24, 62))
            draw.text((24, 576), "头部相机尺度  /  640 × 480 · 68° · 0.85 m", font=font(19), fill="#475859")
            page.paste(render(f"head_{group}"), (24, 609))
            page.save(REVIEW / f"lookalike_{group}.png")
    finally:
        renderer.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", action="store_true", help="render the catalogue and pair comparisons")
    if parser.parse_args().review:
        make_review()
    else:
        build()
