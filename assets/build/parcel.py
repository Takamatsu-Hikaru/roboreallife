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
    # Look-alike of parcel_02 for the L2 task: same size, colour, prefix and sort code; tail 4147 vs 4471.
    ("parcel_06", .160, .090, .110, .50, "FC2611 0937 4147", "B5", (.70, .55, .37)),
]
# Exception parcel for the L4 task: its label is torn, the scanner arch cannot read it.
JAM = ("parcel_07", .200, .090, .100, .55, "FC2611 5803 2290", "--", (.66, .52, .35))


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
    prefix, tail = tracking.rsplit(" ", 1)
    im = Image.new("RGB", (600, 400), "#fffefa")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 599, 399), outline="#222222", width=3)
    d.text((18, 12), COURIER, font=font(31, True), fill="#111111", anchor="lt")
    d.rounded_rectangle((495, 8, 586, 50), radius=5, fill="#111111")
    d.text((540, 30), code, font=font(33, True), fill="#ffffff", anchor="mm")
    d.line((14, 55, 586, 55), fill="#222222", width=3)
    d.text((18, 64), f"运单号  {prefix}", font=font(24, True), fill="#111111", anchor="lt")

    # Fill the central block with four bold, separately spaced digits for the oblique head view.
    d.rectangle((14, 98, 586, 313), fill="#ffffff", outline="#222222", width=3)
    numerals = font(230, True)
    left, top, right, bottom = d.textbbox((0, 0), tail, font=numerals)
    mask = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(mask).text((-left, -top), tail, font=numerals, fill=255)
    mask = mask.resize((532, 188), Image.Resampling.LANCZOS)
    im.paste("#000000", (34, 111), mask)

    x = 20
    for _ in range(70):
        bar = int(rng.integers(1, 4))
        d.rectangle((x, 325, x + bar, 352), fill="#000000")
        x += bar + int(rng.integers(2, 5))
    d.line((14, 361, 586, 361), fill="#222222", width=2)
    d.text((18, 372), f"收件：张**  云栖区 和平路 {10 + seed} 号", font=font(19),
           fill="#111111", anchor="lt")
    im.save(path)


def torn(path, tint, seed):
    """Tear the right part of a label away (kraft shows through) and scuff the rest: unreadable."""
    rng = np.random.default_rng(seed)
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    kraft_rgb = tuple(int(v * 255) for v in tint)
    edge = [(250 + int(rng.integers(-25, 25)), y) for y in range(0, 401, 20)]
    d.polygon([(600, 0), *edge, (600, 400)], fill=kraft_rgb)
    for _ in range(18):          # grey scuffs across the remaining print
        x, y = int(rng.integers(0, 260)), int(rng.integers(90, 400))
        d.line((x, y, x + int(rng.integers(40, 120)), y + int(rng.integers(-12, 12))), fill="#9a9a94", width=int(rng.integers(3, 8)))
    d.rounded_rectangle((300, 150, 560, 250), radius=12, outline="#c8261d", width=8)
    d.text((430, 200), "面单破损", font=font(44, True), fill="#c8261d", anchor="mm")
    im.save(path)


def parcel(row, seed, damaged=False):
    key, dx, dy, dz, mass, tracking, code, tint = row
    folder = PARCEL / key
    folder.mkdir(parents=True, exist_ok=True)
    a = Asset(key, (dx, dy, dz), mass, (.62, .02, .0001),
              "设计标称瓦楞纸快递盒；质量为纸箱加内件的工程估计，非实测。", library=PARCEL,
              friction_basis="瓦楞纸箱与胶带的设计接触参数，接触维度 4（含扭转摩擦 0.02 米），未经实测标定。", origin="geometric centre",
              tracking_number=tracking, sort_code=code, label_face=[0, 0, 1])
    # The L2 pair shares kraft grain, small print and barcode pattern. Only the tail digits differ.
    print_seed = 2 if key == "parcel_06" else seed
    kraft(folder / "kraft.png", tint, print_seed)
    label(folder / "label.png", tracking, code, print_seed)
    if damaged:
        torn(folder / "label.png", tint, seed)
    a.material("kraft", (1, 1, 1), rough=.86, texture="kraft.png")
    a.material("label", (1, 1, 1), rough=.55, texture="label.png")
    a.mesh["kraft"].box((0, 0, 0), (dx, dy, dz))
    # The existing top-face label uses the long physical axis for the line of digits.
    lx, ly = min(.15, dx * .75), min(.10, dy * .80)
    # A 0.8 mm slab whose top sits 0.2 mm proud of the carton: a closed mesh, no z-fighting, and
    # within the 0.3 mm envelope tolerance of the asset check. Top-face UVs: right = -X, up = -Y.
    face_uv = [((0, 0), (1, 0), (1, 1), (0, 1))] * 6
    face_uv[4] = ((1, 0), (1, 1), (0, 1), (0, 0))
    a.mesh["label"].box((0, 0, dz / 2 - .0002), (lx, ly, .0008), face_uv=face_uv)
    # condim 4: torsional friction keeps a carton gripped near one end from pitching about the finger axis.
    a.collision("box", (0, 0, 0), (dx, dy, dz), 1, condim=4)
    a.save()


TABLE_TOP = .76          # parcel centres at ~0.805 m, the proven horizontal-grasp height


def table():
    a = Asset("infeed_table", (.40, .40, TABLE_TOP), 14., (.55, .005, .0001),
              "设计标称快递收件台（钢架 + 复合板台面）。", library=PARCEL, origin="floor centre",
              top_height_m=TABLE_TOP)
    a.material("frame", (.83, .30, .050), rough=.52, metal=.17)
    a.material("board", (.15, .16, .16), rough=.75)
    a.material("ply_light", (.61, .49, .33), rough=.83)
    a.material("ply_dark", (.37, .28, .17), rough=.84)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.mesh["frame"].box((sx*.18, sy*.18, (TABLE_TOP - .02)/2), (.04, .04, TABLE_TOP - .02))
            a.collision(f"leg_{int(sx > 0)}{int(sy > 0)}", (sx*.18, sy*.18, (TABLE_TOP - .02)/2), (.04, .04, TABLE_TOP - .02), .5)
    # Thin laminate and plywood plies share the original tabletop envelope, including the corners.
    a.mesh["board"].box((0, 0, TABLE_TOP - .0015), (.40, .40, .003))
    for i in range(5):
        layer = "ply_light" if i % 2 == 0 else "ply_dark"
        a.mesh[layer].box((0, 0, TABLE_TOP - .020 + .0034 * (i + .5)), (.40, .40, .0034))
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
    rng = np.random.default_rng(73)
    rubber = np.array([37, 43, 44]) + rng.normal(0, 2.1, (512, 128, 1))
    belt = Image.fromarray(np.uint8(np.clip(rubber, 0, 255)))
    d = ImageDraw.Draw(belt)
    for y in range(0, 512, 16):
        d.line((0, y, 127, y), fill="#343b3d", width=1)
    for _ in range(70):
        x, y = rng.integers((6, 6), (114, 495))
        d.line((x, y, x + int(rng.integers(-3, 4)), y + int(rng.integers(2, 13))), fill="#394344")
    d.line((0, 21, 127, 25), fill="#242828", width=3)
    belt.save(a.folder / "belt.png")
    a.material("belt", (1, 1, 1), rough=.84, texture="belt.png")
    a.material("alu", (.86, .305, .058), rough=.52, metal=.19)
    a.material("guard", (.79, .286, .062), rough=.51, metal=.24)
    a.mesh["belt"].box((0, 0, BELT_TOP - .01), (BELT_W, BELT_L, .02))
    a.collision("belt", (0, 0, BELT_TOP - .01), (BELT_W, BELT_L, .02), 5)
    for sx in (-1, 1):
        x = sx * (BELT_W/2 + .02)
        a.mesh["alu"].box((x, 0, BELT_TOP - .06), (.04, BELT_L, .12))
        a.collision(f"side_{int(sx > 0)}", (x, 0, BELT_TOP - .06), (.04, BELT_L, .12), 3)
        # The far side has a steel guard. The feeding side retains its open reach envelope.
        if sx > 0:
            a.mesh["guard"].box((x, 0, BELT_TOP + .035), (.02, BELT_L, .07))
            a.collision("guard_far", (x, 0, BELT_TOP + .035), (.02, BELT_L, .07), .4)
        for y in (-BELT_L/2 + .08, 0, BELT_L/2 - .08):
            a.mesh["alu"].box((x, y, (BELT_TOP - .12)/2), (.04, .04, BELT_TOP - .12))
            a.collision(f"leg_{int(sx > 0)}_{int(y*100)}", (x, y, (BELT_TOP - .12)/2), (.04, .04, BELT_TOP - .12), .6)
    a.save()


TRAY = (.34, .18, .07)       # exception tray, outer x, y, height; walls and floor 1 cm
TRAY_WALL = .01


def exception_tray():
    """Red plastic exception tray that sits on the infeed table. Origin: centre of its underside."""
    x, y, h = TRAY
    w = TRAY_WALL
    a = Asset("exception_tray", TRAY, 1.2, (.5, .005, .0001), "设计标称塑料异常件筐（外形 340 × 180 × 70 毫米，壁厚 10 毫米）。",
              library=PARCEL, origin="centre of the underside", friction_basis="塑料筐的设计接触参数，未经实测标定。",
              inner_m=[round(x - 2 * w, 4), round(y - 2 * w, 4)], floor_top_m=w)
    sign = Image.new("RGB", (400, 120), "#f4f1e8")
    d = ImageDraw.Draw(sign)
    d.rectangle((0, 0, 399, 119), outline="#222222", width=4)
    d.text((200, 60), "异常件", font=font(70, True), fill="#c8261d", anchor="mm")
    sign.save(a.folder / "sign.png")
    a.material("plastic", (.80, .16, .12), rough=.5)
    a.material("sign", (1, 1, 1), rough=.6, texture="sign.png")
    parts = [("floor", (0, 0, w / 2), (x, y, w)),
             ("wall_near", (-(x - w) / 2, 0, h / 2), (w, y, h)), ("wall_far", ((x - w) / 2, 0, h / 2), (w, y, h)),
             ("wall_left", (0, (y - w) / 2, h / 2), (x - 2 * w, w, h)), ("wall_right", (0, -(y - w) / 2, h / 2), (x - 2 * w, w, h))]
    for name, pos, size in parts:
        a.mesh["plastic"].box(pos, size)
        a.collision(name, pos, size, 1)
    # Sign on the wall facing the robot (-X): a 0.8 mm slab 0.2 mm proud (as the parcel labels).
    a.mesh["sign"].box((-x / 2 + .0002, 0, h / 2), (.0008, .12, .036))
    a.save()


if __name__ == "__main__":
    for i, row in enumerate(PARCELS):
        parcel(row, i + 1)
    parcel(JAM, 7, damaged=True)
    exception_tray()
    (PARCEL / "infeed_table").mkdir(parents=True, exist_ok=True)
    table()
    (PARCEL / "conveyor").mkdir(parents=True, exist_ok=True)
    conveyor()
    (PARCEL / "LICENSE").write_text("Procedural models, labels and textures in this folder: CC0-1.0. "
                                    "Courier, names and addresses are fictional.\n", encoding="utf-8")
