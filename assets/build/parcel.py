"""Parcel-station library: kraft cartons with shipping labels, an infeed table and a belt conveyor.

Run on a node with Pillow, PyYAML, NumPy and a CJK font (RRL_FONT / RRL_FONT_BOLD):
    python assets/build/parcel.py
Everything is original and distributed as CC0-1.0; the courier, people and addresses are fictional.
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from cartons import font
from common import ASSETS, Asset

PARCEL = ASSETS / "parcel"
COURIER = "风驰快递"

# key, depth (x), width (y, grasped across; <= 90 mm so the open fingers fit between neighbours),
# height, mass kg, tracking number, sort code, tint
PARCELS = [
    ("parcel_01", .160, .090, .110, .52, "FC2611 0937 4417", "B3", (.72, .56, .38)),
    ("parcel_02", .160, .090, .110, .50, "FC2611 0937 4471", "B5", (.70, .55, .37)),
    ("parcel_03", .160, .085, .080, .38, "FC2611 2208 0153", "A1", (.75, .60, .42)),
    ("parcel_04", .220, .115, .100, .80, "FC2611 6612 9038", "C2", (.67, .51, .34)),
    ("parcel_05", .180, .100, .085, .47, "FC2611 3150 7726", "A4", (.78, .64, .46)),
]


def kraft(path, tint, seed):
    rng = np.random.default_rng(seed)
    w, h = 512, 512
    base = np.array(tint) * 255
    noise = rng.normal(0, 9, (h, w, 1)) + rng.normal(0, 4, (h, 1, 1))   # fibres run across
    img = np.clip(base + noise, 0, 255).astype(np.uint8)
    im = Image.fromarray(img).filter(ImageFilter.GaussianBlur(.6))
    d = ImageDraw.Draw(im)
    # Clear packing tape across the middle, slightly glossy.
    d.rectangle((0, 214, w, 298), fill=tuple(int(v * 255 * .92 + 12) for v in tint))
    im.save(path)


def label(path, tracking, code, seed):
    """Thermal shipping label, 600 x 400 px, printed area faces up (+Z)."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGB", (600, 400), "#f7f7f2")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 599, 399), outline="#222222", width=4)
    d.text((18, 14), COURIER, font=font(40, True), fill="#111111", anchor="lt")
    d.rounded_rectangle((470, 10, 588, 80), radius=10, fill="#111111")
    d.text((529, 45), code, font=font(46, True), fill="#ffffff", anchor="mm")
    d.line((10, 92, 590, 92), fill="#222222", width=3)
    # Tracking number in large digits: the subject has to read the tail to pick the right parcel.
    d.text((18, 104), "运单号", font=font(24), fill="#111111", anchor="lt")
    d.text((18, 136), tracking, font=font(52, True), fill="#000000", anchor="lt")
    x = 20
    for _ in range(70):
        bar = int(rng.integers(1, 4))
        d.rectangle((x, 206, x + bar, 268), fill="#000000")
        x += bar + int(rng.integers(2, 5))
    d.line((10, 282, 590, 282), fill="#222222", width=2)
    d.text((18, 292), "收件：张** 138****" + tracking[-2:], font=font(26), fill="#111111", anchor="lt")
    d.text((18, 332), "云栖区 和平路 " + str(10 + seed) + " 号 驿站代收", font=font(24), fill="#111111", anchor="lt")
    im.save(path)


def parcel(row, seed):
    key, dx, dy, dz, mass, tracking, code, tint = row
    folder = PARCEL / key
    folder.mkdir(parents=True, exist_ok=True)
    a = Asset(key, (dx, dy, dz), mass, (.62, .02, .0001),
              "设计标称瓦楞纸快递盒；质量为纸箱加内件的工程估计，非实测。", library=PARCEL,
              friction_basis="瓦楞纸箱与胶带的设计接触参数，接触维度 4（含扭转摩擦 0.02 米），未经实测标定。", origin="geometric centre",
              tracking_number=tracking, sort_code=code, label_face=[0, 0, 1])
    kraft(folder / "kraft.png", tint, seed)
    label(folder / "label.png", tracking, code, seed)
    a.material("kraft", (1, 1, 1), rough=.86, texture="kraft.png")
    a.material("label", (1, 1, 1), rough=.55, texture="label.png")
    a.mesh["kraft"].box((0, 0, 0), (dx, dy, dz))
    # Label on the top face, slightly proud of the carton, reading upright for someone facing +X.
    lx, ly = min(.15, dx * .75), min(.10, dy * .80)
    # A 0.8 mm slab whose top sits 0.2 mm proud of the carton: a closed mesh, no z-fighting, and
    # within the 0.3 mm envelope tolerance of the asset check. Top-face UVs: image up = +X.
    a.mesh["label"].box((0, 0, dz / 2 - .0002), (lx, ly, .0008))
    # condim 4: torsional friction keeps a carton gripped near one end from pitching about the finger axis.
    a.collision("box", (0, 0, 0), (dx, dy, dz), 1, condim=4)
    a.save()


TABLE_TOP = .76          # parcel centres at ~0.805 m, the proven horizontal-grasp height


def table():
    a = Asset("infeed_table", (.40, .40, TABLE_TOP), 14., (.55, .005, .0001),
              "设计标称快递收件台（钢架 + 复合板台面）。", library=PARCEL, origin="floor centre",
              top_height_m=TABLE_TOP)
    a.material("frame", (.30, .33, .36), rough=.45, metal=.6)
    a.material("board", (.80, .78, .72), rough=.75)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.mesh["frame"].box((sx*.18, sy*.18, (TABLE_TOP - .02)/2), (.04, .04, TABLE_TOP - .02))
            a.collision(f"leg_{int(sx > 0)}{int(sy > 0)}", (sx*.18, sy*.18, (TABLE_TOP - .02)/2), (.04, .04, TABLE_TOP - .02), .5)
    a.mesh["board"].box((0, 0, TABLE_TOP - .01), (.40, .40, .02))
    a.collision("top", (0, 0, TABLE_TOP - .01), (.40, .40, .02), 4)
    a.save()


BELT_TOP = .74          # proven reach height for horizontal grasps (TCP ~0.79)
BELT_L, BELT_W = 1.60, .42


def conveyor():
    """Static belt conveyor along Y. Origin: floor under the belt centre; the belt runs along +Y."""
    a = Asset("conveyor", (BELT_W + .08, BELT_L, BELT_TOP + .07), 85., (.80, .005, .0001),
              "设计标称皮带输送机（铝型材机架、黑色 PVC 皮带、两侧低挡板）。", library=PARCEL,
              origin="floor under the belt centre; belt runs along +Y", belt_top_m=BELT_TOP,
              belt_width_m=BELT_W, belt_length_m=BELT_L,
              friction_basis="PVC 皮带的设计接触参数，未经实测标定。")
    belt = Image.new("RGB", (64, 256), "#1d1e20")
    d = ImageDraw.Draw(belt)
    for y in range(0, 256, 8):
        d.line((0, y, 63, y), fill="#26282b", width=2)
    belt.save(a.folder / "belt.png")
    a.material("belt", (1, 1, 1), rough=.85, texture="belt.png", texrepeat="3 20")
    a.material("alu", (.78, .80, .82), rough=.35, metal=.75)
    a.material("guard", (.95, .78, .10), rough=.5)
    a.material("roller", (.55, .57, .60), rough=.3, metal=.8)
    a.mesh["belt"].box((0, 0, BELT_TOP - .01), (BELT_W, BELT_L, .02))
    a.collision("belt", (0, 0, BELT_TOP - .01), (BELT_W, BELT_L, .02), 5)
    for sx in (-1, 1):
        x = sx * (BELT_W/2 + .02)
        a.mesh["alu"].box((x, 0, BELT_TOP - .06), (.04, BELT_L, .12))
        a.collision(f"side_{int(sx > 0)}", (x, 0, BELT_TOP - .06), (.04, BELT_L, .12), 3)
        # Yellow guard rail on the far side only: induction stations leave the feeding side open.
        if sx > 0:
            a.mesh["guard"].box((x, 0, BELT_TOP + .035), (.02, BELT_L, .07))
            a.collision("guard_far", (x, 0, BELT_TOP + .035), (.02, BELT_L, .07), .4)
        for y in (-BELT_L/2 + .08, 0, BELT_L/2 - .08):
            a.mesh["alu"].box((x, y, (BELT_TOP - .12)/2), (.04, .04, BELT_TOP - .12))
            a.collision(f"leg_{int(sx > 0)}_{int(y*100)}", (x, y, (BELT_TOP - .12)/2), (.04, .04, BELT_TOP - .12), .6)
    for y in (-BELT_L/2 + .02, BELT_L/2 - .02):
        a.mesh["roller"].tube((-BELT_W/2, y, BELT_TOP - .02), (BELT_W/2, y, BELT_TOP - .02), .02, n=16)
    a.save()


if __name__ == "__main__":
    for i, row in enumerate(PARCELS):
        parcel(row, i + 1)
    (PARCEL / "infeed_table").mkdir(parents=True, exist_ok=True)
    table()
    (PARCEL / "conveyor").mkdir(parents=True, exist_ok=True)
    conveyor()
    (PARCEL / "LICENSE").write_text("Procedural models, labels and textures in this folder: CC0-1.0. "
                                    "Courier, names and addresses are fictional.\n", encoding="utf-8")
