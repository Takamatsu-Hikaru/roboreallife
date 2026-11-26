"""Household kitchen library: a matching set of six tea tins, a coffee tin, a food box and a glass tumbler.

Run on a node with Pillow, PyYAML, NumPy and a CJK font (RRL_FONT / RRL_FONT_BOLD):
    python assets/build/home.py
Everything is original and distributed as CC0-1.0; the brand 山岚茶舍 is fictional.
"""

from PIL import Image, ImageDraw

from cartons import font
from common import ASSETS, Asset

LIB = ASSETS / "home"
FLAT = [(.02, .02)] * 4
FULL = [(0, 0), (1, 0), (1, 1), (0, 1)]

TIN = (.056, .056, .100)         # square tinplate caddy, 50 g of leaf
LID = .012
# key, name, accent colour. The accent is shared by the lid, the waist band and the tray pad.
TEAS = (
    ("tea_black", "红茶", "#b3322a"),
    ("tea_green", "绿茶", "#3d8a46"),
    ("tea_oolong", "乌龙", "#b8832a"),
    ("tea_puer", "普洱", "#6e4330"),
    ("tea_white", "白茶", "#7f8c93"),
    ("tea_flower", "花茶", "#c4567c"),
)


def rgb(hexcode):
    return tuple(int(hexcode[i:i + 2], 16) / 255 for i in (1, 3, 5))


def faces(front):
    """Box UVs: the -X face (towards the robot) shows the whole print, the others its plain corner."""
    return [front, FLAT, FLAT, FLAT, FLAT, FLAT]


def lid_label(path, name, ink):
    # 240 px over 0.96 x 56 mm: about 4.5 px/mm, so each 100 px character is about 22 mm tall.
    im = Image.new("RGB", (240, 240), ink)
    d = ImageDraw.Draw(im)
    d.ellipse((10, 10, 230, 230), fill="#ffffff")
    d.text((120, 122), name, font=font(100, True), fill=ink, anchor="mm")
    im.save(path, optimize=True)


def tin(key, name, accent, *, brand="山岚茶舍", body="#efe7d6", mass=.16, kind="茶叶罐"):
    x, y, z = TIN
    a = Asset(key, TIN, mass, (.7, .01, .0001),
              f"设计标称方形马口铁{kind}（56×56×100 mm）装 50 g 内容物的工程估重；{name}。",
              library=LIB, friction_basis="哑光涂装马口铁的设计接触参数，未经实测标定。",
              origin="geometric centre", label=name, set=brand)

    def art(d, w, h):
        d.rectangle((0, 0, w, h), fill=body)
        d.rectangle((0, h * .30, w, h * .72), fill=accent)
        d.text((w / 2, h * .40), brand, font=font(34, True), fill="#ffffff", anchor="mm")
        d.text((w / 2, h * .60), name, font=font(64, True), fill="#ffffff", anchor="mm")
        d.text((w / 2, h * .88), "50 g", font=font(26), fill="#6d6558", anchor="mm")
    im = Image.new("RGB", (240, 380), body)
    art(ImageDraw.Draw(im), *im.size)
    im.save(a.folder / "print.png", optimize=True)
    lid_label(a.folder / "lid.png", name, accent)
    a.material("print", (1, 1, 1), rough=.42, metal=.08, texture="print.png")
    a.material("lid", rgb(accent), rough=.36, metal=.12)
    a.material("lid_print", (1, 1, 1), rough=.4, texture="lid.png")
    a.mesh["print"].box((0, 0, -LID / 2), (x, y, z - LID), face_uv=faces(FULL))
    a.mesh["lid"].box((0, 0, z / 2 - LID / 2), (x, y, LID))
    # 0.2 mm under the box top: the print stays inside the 0.3 mm dimension tolerance.
    a.mesh["lid_print"].box((0, 0, z / 2 - .0002), (x * .96, y * .96, .0008),
                            face_uv=[FLAT, FLAT, FLAT, FLAT, FULL, FLAT])
    a.collision("tin", (0, 0, 0), TIN, 1, condim=4)
    a.save()


FOOD_BOX = (.12, .08, .06)       # 380 ml PP food container, length along X, width along Y


def food_box():
    # A box, not a cylinder: MuJoCo gives a cylinder on a box one contact point, and a 48 mm travel cup
    # rocked and tipped at 25.4 degrees instead of 27.6 on the asset tilt test (H1 r1).
    x, y, z = FOOD_BOX
    lid = .014
    a = Asset("food_box", FOOD_BOX, .12, (.6, .01, .0001),
              "设计标称 380 ml PP 保鲜盒（120×80×60 mm，空盒带盖）的工程估重。", library=LIB,
              friction_basis="PP 盒身的设计接触参数，未经实测标定。", origin="geometric centre")
    a.material("tub", (.90, .92, .91), rough=.28, alpha=.62)
    a.material("lid", (.29, .50, .66), rough=.45)
    a.material("tab", (.22, .40, .54), rough=.5)
    a.mesh["tub"].box((0, 0, -lid / 2), (x - .002, y - .002, z - lid))
    a.mesh["lid"].box((0, 0, z / 2 - lid / 2), (x, y, lid))
    # Snap tabs on the two long sides, inside the bounding box.
    for s in (-1, 1):
        a.mesh["tab"].box((0, s * (y / 2 - .0006), z / 2 - lid - .004), (.03, .0012, .008))
    a.collision("box", (0, 0, 0), FOOD_BOX, 1, condim=4)
    a.save()


def glass_tumbler():
    r, h = .036, .095
    a = Asset("glass_tumbler", (2 * r, 2 * r, h), .21, (.6, .01, .0001),
              "设计标称 300 ml 钠钙玻璃直身杯（Ø72×95 mm，空杯）的工程估重。", library=LIB,
              friction_basis="玻璃的设计接触参数，未经实测标定。", origin="geometric centre")
    a.material("glass", (.80, .86, .87), rough=.08, metal=.0, alpha=.42)
    a.material("base", (.72, .80, .81), rough=.10, alpha=.70)
    a.mesh["glass"].lathe(((.034, -.040), (.036, -.036), (.036, .0475), (.033, .0475), (.033, -.034)), n=36)
    a.mesh["base"].lathe(((.0001, -.0475), (.034, -.0475), (.036, -.040), (.033, -.034), (.0001, -.034)), n=36)
    a.collision("glass", (0, 0, 0), (2 * r, 2 * r, h), 1, shape="cylinder", condim=4)
    a.save()


if __name__ == "__main__":
    for key, name, accent in TEAS:
        tin(key, name, accent)
    tin("coffee_tin", "咖啡", "#c9a46a", brand="山岚咖啡", body="#2a2420", mass=.18, kind="咖啡罐")
    food_box()
    glass_tumbler()
    (LIB / "LICENSE").write_text("Procedural models and prints in this folder: CC0-1.0. Brands are fictional.\n",
                                 encoding="utf-8")
