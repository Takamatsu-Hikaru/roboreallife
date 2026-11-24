"""Walk-in cooler fixtures for the store v1 scene (docs/scene-store-spec.md, reference board
docs/refs/store-reference.md): a gravity-flow lane bay, a stock shelf and the cooler room.

    python assets/build/cooler.py          # writes assets/cooler/<id>/

Local frames: X points away from the stocking corridor (into the bay / shelf / store), Y runs along
the wall, Z is up; the origin is the centre of the corridor-side bottom edge. The room's origin is
the corridor centre on the floor. Textures: CC0 sets from ambientCG kept in assets/third_party/.
"""

import numpy as np
from PIL import Image, ImageOps

from common import ASSETS, Asset, pitch

COOLER = ASSETS / "cooler"
THIRD = ASSETS / "third_party"
POST = .03


def font(size, bold=False):
    import os
    from PIL import ImageFont
    return ImageFont.truetype(os.environ["RRL_FONT_BOLD" if bold else "RRL_FONT"], size)


# Shelf-edge price tags (fictional products, the v1 drinks family) and a cooler controller display.
TAGS = [("砾汀序 矿泉水", "¥2.0"), ("橘穗屿 橙汁", "¥4.5"), ("澄棱记 乌龙 无糖", "¥5.0"), ("澄棱记 乌龙 微糖", "¥5.0"),
        ("弧跃汀 电解质", "¥5.5"), ("茸果笺 黄桃", "¥4.0"), ("焙时岬 冷萃", "¥6.5")]


def price_strip(path):
    """One shelf edge: seven yellow tags, left to right as a shopper sees them (lane 7 ... 1)."""
    from PIL import ImageDraw
    w, h = 1792, 120
    img = Image.new("RGB", (w, h), "#f4f2ec")
    d = ImageDraw.Draw(img)
    cell = w // len(TAGS)
    for i, (name, price) in enumerate(reversed(TAGS)):
        x0 = i * cell + 10
        d.rectangle((x0, 10, x0 + cell - 20, h - 10), fill="#f6c84a", outline="#7a6a3a", width=3)
        d.text((x0 + 12, 22), name, font=font(30), fill="#1e1e1e")
        d.text((x0 + cell - 32, h - 20), price, font=font(40, True), fill="#b3261e", anchor="rb")
    img.save(path)


def controller_panel(path):
    from PIL import ImageDraw
    img = Image.new("RGB", (512, 384), "#c9cbc7")
    d = ImageDraw.Draw(img)
    d.rectangle((60, 60, 452, 170), fill="#101814", outline="#555", width=4)
    d.text((256, 116), "3.2°C", font=font(72, True), fill="#ffb347", anchor="mm")
    d.text((256, 215), "冷却运转中", font=font(36), fill="#222", anchor="mm")
    for k, (x, colour) in enumerate(((150, "#e0a020"), (256, "#d33")), 1):
        d.ellipse((x - 22, 270, x + 22, 314), fill=colour, outline="#333", width=3)
    d.text((362, 292), "电源", font=font(30), fill="#222", anchor="mm")
    d.rectangle((330, 250, 394, 334), outline="#333", width=3)
    img.save(path)


def maps(a, source, prefix, grade=None, size=512):
    """Resize one ambientCG set into the asset folder; optionally recolour the base map."""
    src = THIRD / f"ambientcg_{source}"
    out = {}
    for key, role in (("color", "rgb"), ("roughness", "roughness"), ("normalgl", "normal")):
        img = Image.open(src / f"{key}.jpg").convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
        if key == "color" and grade:
            img = ImageOps.colorize(ImageOps.grayscale(img), *grade)
        name = f"{prefix}-{key}.png"
        img.save(a.folder / name, optimize=True)
        out[role] = name
    return out


# ---------------------------------------------------------------- gravity-flow lane bay
SLOPE = 7.0                     # down toward the store; Madix states 5 deg, Japanese stores look 5-10
D, W, H = .62, .70, 1.95        # shelf depth along the lanes, bay width, height
LANES, LANE_W = 7, .088
# Top of each shelf at its corridor (loading) end; 0.30 m apart (stores show about 0.30-0.33 m), which
# leaves a carried bottle 3.5 cm under the shelf above while it moves in over the dividers.
BACK = [.22, .52, .82, 1.12, 1.42, 1.72]
PLATE_T, DIV_H, STOP_H = .010, .028, .075     # low divider strips, as in reference photos 02/19
# Lane surface: PE slide rails under a PET bottle. tan(7 deg) = 0.123, so mu = 0.11 lets a bottle
# glide down slowly (about 0.13 m/s^2; with 0.10 it reached the queue fast enough to topple after
# a robot release). Priority makes this friction govern the pair (MuJoCo otherwise takes the max).
LANE_FRICTION = (.11, .003, .0001)


def bay():
    rot, quat = pitch(SLOPE)
    tan = np.tan(np.radians(SLOPE))
    normal = rot @ np.array([0., 0., 1.])
    inner = W - 2 * POST
    length = (D - .002 - PLATE_T * np.sin(np.radians(SLOPE))) / np.cos(np.radians(SLOPE))
    a = Asset("gravity_bay", (D, W, H), 46., (.35, .004, .0001),
              "设计标称便利店冷藏库重力货道单节（6 层斜层板、每层 7 道）；白色喷涂钢板与立柱、塑料滑轨和隔条、亚克力前挡，质量为工程估计。",
              library=COOLER, origin="centre of the corridor-side bottom edge; lanes run along +X toward the store, sloping down",
              slope_deg=SLOPE, lane_count=LANES, lane_width_m=LANE_W,
              lane_centres_y_m=[round((j - (LANES - 1) / 2) * LANE_W, 4) for j in range(LANES)],
              shelf_back_heights_m=BACK, shelf_front_heights_m=[round(float(z - D * tan), 4) for z in BACK],
              shelf_depth_m=D, divider_height_m=DIV_H, front_stop_height_m=STOP_H, lane_friction=list(LANE_FRICTION),
              friction_basis="立柱与前挡按喷涂钢/亚克力的设计值；滑面按 PE 滑轨对 PET 的低摩擦取 0.10，小于 tan7°=0.123，瓶子能自己缓慢下滑（物理测试校验）。",
              third_party=["assets/third_party/ambientcg_metal028/source.yaml"])
    a.material("powder", (1, 1, 1), rough=.5, layers=maps(a, "metal028", "powder", ((168, 168, 162), (247, 247, 243))))
    a.material("slot", (.20, .21, .22), rough=.7)
    a.material("divider", (.93, .48, .64), rough=.45)
    a.material("acrylic", (.86, .92, .96), rough=.05, alpha=.28)
    a.material("rail", (.95, .95, .93), rough=.35)
    price_strip(a.folder / "price_strip.png")
    a.material("tag", (1, 1, 1), rough=.5, texture="price_strip.png")
    for x in (POST / 2, D - POST / 2):
        for sy in (-1, 1):
            y = sy * (W / 2 - POST / 2)
            a.mesh["powder"].box((x, y, H / 2), (POST, POST, H))
            a.collision(f"post_{int(x > D / 2)}{int(sy > 0)}", (x, y, H / 2), (POST, POST, H), 3)
    # Slotted uprights: a column of dark slots on the corridor face of the rear posts.
    for sy in (-1, 1):
        for z in np.arange(.10, H - .05, .025):
            a.mesh["slot"].box((.0006, sy * (W / 2 - POST / 2), z), (.001, .008, .012))
    for level, top in enumerate(BACK):
        def on_plate(y, lift):
            # Point above the plate's top surface, mid-way along the lane, lifted along its normal.
            return np.array([D / 2, y, top - D / 2 * tan]) + lift * normal
        centre = on_plate(0, -PLATE_T / 2)
        a.mesh["powder"].box(centre, (length, inner, PLATE_T), rot=rot)
        a.collision(f"shelf_{level}", centre, (length, inner, PLATE_T), 2, condim=3, quat=quat,
                    friction=LANE_FRICTION, priority=1)
        for y in np.arange(-inner / 2 + .006, inner / 2 - .005, .011):   # slide rails
            a.mesh["rail"].box(on_plate(y, .001), (length - .01, .003, .002), rot=rot)
        for j in range(LANES + 1):
            y = (j - LANES / 2) * LANE_W
            c = on_plate(y, DIV_H / 2)
            a.mesh["divider"].box(c, (length - .03, .003, DIV_H), rot=rot)
            a.collision(f"divider_{level}_{j}", c, (length - .03, .003, DIV_H), .1, condim=3, quat=quat,
                        friction=LANE_FRICTION, priority=1)
        front = top - D * tan
        stop = (D - .006, 0, front + STOP_H / 2 - .006)
        a.mesh["acrylic"].box(stop, (.004, inner, STOP_H + .012))
        a.collision(f"stop_{level}", stop, (.004, inner, STOP_H + .012), .3)
        a.mesh["rail"].box((D - .0015, 0, front - .03), (.002, inner, .04))
        # One printed strip per shelf edge. The +X face is the shopper's side; seen from the store
        # +Y is to the right, so the box's default U (along +Y) reads left to right.
        a.mesh["tag"].box((D - .0012, 0, front - .03), (.0012, inner - .01, .03))
    a.save()


# ---------------------------------------------------------------- stock shelf
SD, SW, SH = .45, 1.0, 1.95
STOCK_LEVELS = [.22, .56, .90, 1.24, 1.58]


def stock_shelf():
    a = Asset("stock_shelf", (SD, SW, SH), 38., (.35, .004, .0001),
              "设计标称冷藏库库存架（5 层平层板，白色喷涂钢）；质量为工程估计。",
              library=COOLER, origin="centre of the corridor-side bottom edge; shelves run along Y",
              shelf_heights_m=STOCK_LEVELS, shelf_depth_m=SD, lip_height_m=.012,
              friction_basis="喷涂钢板的设计接触参数，未经实测。",
              third_party=["assets/third_party/ambientcg_metal028/source.yaml"])
    a.material("powder", (1, 1, 1), rough=.5, layers=maps(a, "metal028", "powder", ((168, 168, 162), (247, 247, 243))))
    a.material("slot", (.20, .21, .22), rough=.7)
    for x in (POST / 2, SD - POST / 2):
        for sy in (-1, 1):
            y = sy * (SW / 2 - POST / 2)
            a.mesh["powder"].box((x, y, SH / 2), (POST, POST, SH))
            a.collision(f"post_{int(x > SD / 2)}{int(sy > 0)}", (x, y, SH / 2), (POST, POST, SH), 3)
    for sy in (-1, 1):
        for z in np.arange(.10, SH - .05, .025):
            a.mesh["slot"].box((.0006, sy * (SW / 2 - POST / 2), z), (.001, .008, .012))
    inner = SW - 2 * POST
    for level, top in enumerate(STOCK_LEVELS):
        a.mesh["powder"].box((SD / 2, 0, top - .006), (SD - .002, inner, .012))
        a.collision(f"shelf_{level}", (SD / 2, 0, top - .006), (SD - .002, inner, .012), 2, condim=3)
        a.mesh["powder"].box((.004, 0, top + .006), (.006, inner, .012))       # corridor-side lip
        a.collision(f"lip_{level}", (.004, 0, top + .006), (.006, inner, .012), .1)
    a.mesh["powder"].box((SD - .004, 0, SH / 2), (.006, inner, SH - .02))          # back panel
    a.collision("back", (SD - .004, 0, SH / 2), (.006, inner, SH - .02), 2)
    a.save()


# ---------------------------------------------------------------- cooler room
LX = 1.35                  # half length of the corridor
# Store-side door line just beyond the bays and the stock-side wall behind the stock shelf, for a
# 1.10 m corridor (bays 0.62 m deep, stock shelf 0.45 m deep).
Y_DOORS, Y_WALL = -1.22, 1.03
CEIL = 2.30
GLOW = Y_DOORS - .26           # bright store interior seen through the doors


def room():
    # Floor slab from -18 mm to +2 mm (2 mm above the robot model's own ground plane, which would
    # otherwise z-fight with it), ceiling 5 cm thick.
    dims = (2 * LX, Y_WALL + .05 - GLOW, CEIL + .068)
    a = Asset("cooler_room", dims, 9000., (.6, .005, .0001),
              "设计标称便利店饮料冷藏库：铝花纹防滑地板、米白保温库板墙和顶、两盏暖色顶灯、卖场侧铝框玻璃门与门外卖场光；场景中固定。",
              library=COOLER, origin="corridor centre on the floor; X along the corridor, -Y toward the store",
              door_line_y_m=Y_DOORS, stock_wall_y_m=Y_WALL, ceiling_m=CEIL, door_pitch_m=W,
              third_party=["assets/third_party/ambientcg_diamondplate001/source.yaml",
                           "assets/third_party/ambientcg_plastic010/source.yaml",
                           "assets/third_party/ambientcg_metal009/source.yaml"])
    a.material("tread", (1, 1, 1), rough=.45, metal=.8, layers=maps(a, "diamondplate001", "tread"),
               texrepeat="5 4")
    a.material("panel", (1, 1, 1), rough=.6, layers=maps(a, "plastic010", "panel", ((196, 190, 172), (238, 233, 218))),
               texrepeat="2 2")
    a.material("alu", (1, 1, 1), rough=.35, metal=.85, layers=maps(a, "metal009", "alu"))
    a.material("seam", (.62, .60, .55), rough=.7)
    a.material("lamp", (1., .86, .66), rough=.9, emission="2.2")
    a.material("vent", (.80, .80, .78), rough=.5)
    a.material("glass", (.80, .88, .92), rough=.03, alpha=.14)
    a.material("led", (.92, .96, 1.), rough=.9, emission="3")
    a.material("store", (.97, .98, 1.), rough=.9, emission="1.3")
    span_y = Y_WALL + .05 - GLOW
    mid_y = (Y_WALL + .05 + GLOW) / 2
    a.mesh["tread"].box((0, mid_y, -.008), (2 * LX, span_y, .02))
    a.collision("floor", (0, mid_y, -.008), (2 * LX, span_y, .02), 4)
    a.mesh["panel"].box((0, Y_WALL + .025, CEIL / 2), (2 * LX, .05, CEIL))
    a.collision("wall_stock", (0, Y_WALL + .025, CEIL / 2), (2 * LX, .05, CEIL), 1)
    for sx in (-1, 1):
        x = sx * (LX - .025)
        a.mesh["panel"].box((x, mid_y, CEIL / 2), (.05, span_y, CEIL))
        a.collision(f"wall_end_{int(sx > 0)}", (x, mid_y, CEIL / 2), (.05, span_y, CEIL), 1)
        a.mesh["alu"].box((x - sx * .027, (Y_WALL + Y_DOORS) / 2, .075), (.004, Y_WALL - Y_DOORS, .15))
    a.mesh["panel"].box((0, mid_y, CEIL + .025), (2 * LX, span_y, .05))
    a.collision("ceiling", (0, mid_y, CEIL + .025), (2 * LX, span_y, .05), 1)
    for x in np.arange(-LX + 1.0, LX - .5, 1.0):               # panel seams on the stock-side wall
        a.mesh["seam"].box((x, Y_WALL - .001, CEIL / 2), (.008, .002, CEIL))
    a.mesh["alu"].box((0, Y_WALL - .002, .075), (2 * LX - .1, .004, .15))  # kick plate
    for x in (-.6, .6):                                         # warm ceiling lamps over the corridor
        a.mesh["lamp"].box((x, 0, CEIL - .012), (.62, .09, .024))
    a.mesh["vent"].box((-.95, Y_WALL - .2, CEIL - .14), (.7, .36, .28))
    # Cooler controller on the end wall behind the robot (reference photo 21: grey box, display,
    # lamps, power switch) and the back-room door at the far end of the corridor.
    controller_panel(a.folder / "controller.png")
    a.material("controller", (1, 1, 1), rough=.6, texture="controller.png")
    a.material("door", (.86, .85, .80), rough=.55)
    a.material("window", (.55, .62, .66), rough=.05, alpha=.5)
    face = ((0, 0), (1, 0), (1, 1), (0, 1))
    # Panel faces +X (into the corridor); the box's +X face shows the printed display.
    a.mesh["vent"].box((-LX + .05 + .02, .25, 1.55), (.04, .40, .30))
    a.mesh["controller"].box((-LX + .05 + .0405, .25, 1.55), (.001, .38, .28), face_uv=[face] * 6)
    a.mesh["door"].box((LX - .05 - .015, -.05, 1.0), (.03, .90, 2.0))
    a.mesh["window"].box((LX - .05 - .031, -.05, 1.55), (.002, .30, .40))
    a.mesh["alu"].box((LX - .05 - .045, .30, 1.0), (.03, .03, .22))          # handle
    a.mesh["alu"].box((LX - .05 - .032, -.05, .15), (.004, .90, .30))        # kick plate
    # Shopper-side handles on the glass doors, one per door next to its hinge-side frame.
    for x in np.arange(-1.05 + .08, 1.06 - .5, W):
        a.mesh["alu"].box((x, Y_DOORS - .045, 1.05), (.022, .022, .55))
    for i in range(12):
        a.mesh["seam"].box((-.95 - .3 + i * .055, Y_WALL - .2, CEIL - .281), (.02, .30, .002))
    # Store side: aluminium door frames on the bay pitch, glass, LED strips, bright store beyond.
    for i, x in enumerate(np.arange(-1.05, 1.06, W)):
        a.mesh["alu"].box((x, Y_DOORS - .015, 1.05), (.045, .03, 2.0))
        a.mesh["led"].box((x, Y_DOORS + .001, 1.05), (.012, .002, 1.8))
    for z in (.03, 2.07):
        a.mesh["alu"].box((0, Y_DOORS - .015, z), (2.15, .03, .06))
    a.mesh["glass"].box((0, Y_DOORS - .02, 1.05), (2.1, .006, 2.0))
    a.collision("doors", (0, Y_DOORS - .02, 1.05), (2.1, .006, 2.0), 1)
    a.mesh["store"].box((0, GLOW + .005, CEIL / 2 + .025), (2 * LX, .01, CEIL + .05))
    a.save()


if __name__ == "__main__":
    COOLER.mkdir(parents=True, exist_ok=True)
    bay()
    stock_shelf()
    room()
    (COOLER / "LICENSE").write_text(
        "Procedural geometry in this folder: CC0-1.0. Textures derived from ambientCG CC0 sets "
        "(see each asset's third_party entry).\n", encoding="utf-8")
