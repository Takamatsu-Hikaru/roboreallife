"""Warehouse tote-handling library: small KLT-style totes with a front grip rim, a shelf and a conveyor inlet.

Run on a node with Pillow, PyYAML, NumPy and a CJK font (RRL_FONT / RRL_FONT_BOLD):
    python assets/build/warehouse.py
Everything is original and distributed as CC0-1.0; the location codes are fictional.
"""

import numpy as np
from PIL import Image, ImageDraw

from cartons import font
from common import ASSETS, Asset

WH = ASSETS / "warehouse"
# Small tote, 300 (x, depth) x 200 (y) x 120 (z) mm, with a 12 mm grip rim on the front (-X) face.
TOTE = (.30, .20, .12)
RIM = .012           # rim thickness (z) the fingers pinch
RIM_OUT = .018       # how far the rim stands proud of the front wall


def tag(folder, code, colour):
    im = Image.new("RGB", (320, 120), "#fbfbf6")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 319, 119), outline="#202020", width=5)
    d.rectangle((0, 0, 70, 119), fill=colour)
    d.text((195, 60), code, font=font(58, True), fill="#111111", anchor="mm")
    im.save(folder / "tag.png")


def tote(key, code, rgb, colour, contents_kg):
    x, y, z = TOTE
    shell = .55                                  # empty tote, PP
    a = Asset(key, (x + RIM_OUT, y, z), round(shell + contents_kg, 3), (.5, .02, .0001),
              f"设计标称小号物流周转箱（300×200×120 mm，空箱约 {shell} kg）加内件 {contents_kg} kg 的工程估计。",
              library=WH, friction_basis="聚丙烯箱体的设计接触参数，接触维度 4，未经实测标定。",
              origin="geometric centre of the box body (rim excluded on -X)", location_code=code,
              rim_m={"z_top_from_centre": z/2, "thickness": RIM, "proud": RIM_OUT})
    tag(a.folder, code, colour)
    a.material("pp", rgb, rough=.65)
    a.material("tag", (1, 1, 1), rough=.5, texture="tag.png")
    cx = RIM_OUT / 2                             # body centred so the rim keeps the envelope symmetric in use
    t = .006
    a.mesh["pp"].box((cx, 0, -z/2 + t/2), (x, y, t))                     # floor
    for sx in (-1, 1):
        a.mesh["pp"].box((cx + sx*(x/2 - t/2), 0, 0), (t, y, z))         # front/back walls
    for sy in (-1, 1):
        a.mesh["pp"].box((cx, sy*(y/2 - t/2), 0), (x - 2*t, t, z))       # side walls
    # Grip rim along the top of the front wall.
    a.mesh["pp"].box((cx - x/2 - RIM_OUT/2, 0, z/2 - RIM/2), (RIM_OUT, y, RIM))
    # Location tag on the front wall, below the rim (thin closed slab, 0.2 mm proud).
    fx = cx - x/2 - .0002
    a.mesh["tag"].box((fx + .0004, 0, -.012), (.0008, .12, .045))
    a.collision("floor", (cx, 0, -z/2 + t/2), (x, y, t), 4, condim=4)
    for sx in (-1, 1):
        a.collision(f"wall_x{int(sx > 0)}", (cx + sx*(x/2 - t/2), 0, 0), (t, y, z), 1, condim=4)
    for sy in (-1, 1):
        a.collision(f"wall_y{int(sy > 0)}", (cx, sy*(y/2 - t/2), 0), (x - 2*t, t, z), 1, condim=4)
    a.collision("rim", (cx - x/2 - RIM_OUT/2, 0, z/2 - RIM/2), (RIM_OUT, y, RIM), .3, condim=4)
    a.save()


SHELF_LEVEL = .76


def shelf():
    """Single-bay light-duty shelf, 0.40 deep x 0.90 wide, one working level at 0.76 m."""
    d_, w_, h_ = .40, .90, 1.40
    a = Asset("tote_shelf", (d_, w_, h_), 30., (.4, .005, .0001), "设计标称轻型仓储货架（单节）。", library=WH,
              origin="centre of the picking-side bottom edge; depth along +X", shelf_surface_heights_m=[.36, SHELF_LEVEL, 1.16])
    a.material("upright", (.15, .32, .62), rough=.4, metal=.5)
    a.material("beam", (.92, .48, .10), rough=.45, metal=.4)
    a.material("deck", (.70, .72, .74), rough=.5, metal=.5)
    for sy in (-1, 1):
        for x in (.02, d_ - .02):
            a.mesh["upright"].box((x, sy*(w_/2 - .02), h_/2), (.04, .04, h_))
        a.collision(f"frame_{int(sy > 0)}", (d_/2, sy*(w_/2 - .02), h_/2), (d_, .04, h_), 3)
    for i, top in enumerate((.36, SHELF_LEVEL, 1.16)):
        a.mesh["deck"].box((d_/2, 0, top - .01), (d_ - .04, w_ - .08, .02))
        a.collision(f"deck_{i}", (d_/2, 0, top - .01), (d_ - .04, w_ - .08, .02), 2)
        a.mesh["beam"].box((.02, 0, top - .04), (.04, w_ - .08, .05))
    a.save()


if __name__ == "__main__":
    for key, code, rgb, colour, kg in (
        ("tote_a", "A-03-17", (.16, .38, .70), "#2f6fd0", 1.2),
        ("tote_b", "A-03-71", (.16, .38, .70), "#2f6fd0", 1.0),
        ("tote_c", "B-11-04", (.78, .20, .16), "#d0402f", 1.5),
    ):
        (WH / key).mkdir(parents=True, exist_ok=True)
        tote(key, code, rgb, colour, kg)
    (WH / "tote_shelf").mkdir(parents=True, exist_ok=True)
    shelf()
    (WH / "LICENSE").write_text("Procedural models and labels in this folder: CC0-1.0. Location codes are fictional.\n",
                                encoding="utf-8")
