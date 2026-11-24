"""Convenience-store counter library (FamilyMart / 7-Eleven style front counter): a take-out paper bag
with a folded grip tab, two look-alike fried-snack boxes, three gum bottles and their supply carton.

Run on a node with Pillow, PyYAML, NumPy and a CJK font (RRL_FONT / RRL_FONT_BOLD):
    python assets/build/store_front.py
Everything is original and distributed as CC0-1.0; brands are fictional.
"""

from PIL import Image, ImageDraw

from cartons import font
from common import ASSETS, Asset

LIB = ASSETS / "store_front"
FLAT = [(.02, .02)] * 4          # UVs of a face that only shows the texture's plain corner


def faces(front=((0, 0), (1, 0), (1, 1), (0, 1))):
    """Box UVs: the -X face (towards the robot) shows the whole print, the other faces its corner."""
    return [front, FLAT, FLAT, FLAT, FLAT, FLAT]


def print_png(folder, size, bg, draw):
    im = Image.new("RGB", size, bg)
    draw(ImageDraw.Draw(im), *size)
    im.save(folder / "print.png", optimize=True)


# ------------------------------------------------------------------ take-out bag
# Body: gusset depth (x) x width (y) x height (z). 95 mm deep: a level gripper (136 mm open) closes across
# it with 2 cm to spare each side; at 120 mm the open fingers brushed the bag and pushed it (sf_bag r2).
BAG = (.095, .22, .26)
HANDLE = (.022, .10, .075)      # twisted paper handle pair on top, pinched together


def bag():
    x, y, z = BAG
    hx, hy, hz = HANDLE
    # Origin at the centre of the whole bounding box (body + handles), like every other asset: layouts
    # place objects by half_extents and the judge reads footprints from them. With the origin at the
    # body centre the bag spawned 3.75 cm high and toppled (sf_bag r5 counter_01) and never fit a slot.
    c = -hz / 2                  # body centre below the origin
    a = Asset("takeout_bag", (x, y, z + hz), .62, (.55, .01, .0001),
              "设计标称外卖纸袋（220×95×260 mm，提手 75 mm 高）装两份便当和饮料的工程估重；袋子按刚体处理。",
              library=LIB, friction_basis="牛皮纸袋面与提绳的设计接触参数，未经实测标定。",
              origin="centre of the bounding box (body + handles)",
              handle_m={"thickness": hx, "width": hy, "height": hz, "top_from_centre": (z + hz) / 2})
    def art(d, w, h):
        d.rectangle((0, 0, w, h), fill="#b98a57")
        d.rectangle((0, 0, w, 40), fill="#a1733f")
        d.rounded_rectangle((w*.18, h*.22, w*.82, h*.62), radius=26, fill="#f4ead8")
        d.text((w/2, h*.34), "橙屿便利", font=font(64, True), fill="#2f6a3b", anchor="mm")
        d.text((w/2, h*.50), "外卖  TAKE OUT", font=font(34, True), fill="#6b4a25", anchor="mm")
        d.rectangle((w*.18, h*.70, w*.82, h*.86), fill="#ffffff")
        d.text((w*.22, h*.78), "单号 0417  · 2 件", font=font(36, True), fill="#202020", anchor="lm")
    print_png(a.folder, (512, 600), "#b98a57", art)
    a.material("kraft", (1, 1, 1), rough=.85, texture="print.png")
    a.mesh["kraft"].box((0, 0, c), (x, y, z), face_uv=faces())
    # Order sticker on the +Y end (the narrow face the clerk sees when the bag stands sideways).
    sticker = Image.new("RGB", (240, 300), "#ffffff")
    d = ImageDraw.Draw(sticker)
    d.rectangle((0, 0, 239, 299), outline="#2f6a3b", width=8)
    d.text((120, 70), "外卖单号", font=font(34, True), fill="#2f6a3b", anchor="mm")
    d.text((120, 170), "0417", font=font(78, True), fill="#111111", anchor="mm")
    d.text((120, 250), "2 件 · 已付", font=font(28), fill="#444444", anchor="mm")
    sticker.save(a.folder / "sticker.png", optimize=True)
    a.material("sticker", (1, 1, 1), rough=.5, texture="sticker.png")
    # A 0.2 mm offset keeps the order number clear of the coincident kraft surface.
    a.mesh["sticker"].box((0, y/2 - .0002, c + .02), (.075, .0008, .095),
                          face_uv=[FLAT, FLAT, FLAT, [(0, 0), (1, 0), (1, 1), (0, 1)], FLAT, FLAT])
    # Folded kraft grip tab: the former rope arch showed an opening through the solid grasp volume.
    handle = Image.new("RGB", (240, 180), "#b88a58")
    hd = ImageDraw.Draw(handle)
    for row in range(180):
        shade = round(4 * ((row % 17) / 16 - .5))
        hd.line((0, row, 239, row), fill=(184 + shade, 138 + shade, 88 + shade))
    hd.rectangle((0, 0, 239, 23), fill="#c99d6b")
    hd.line((0, 24, 239, 24), fill="#976d43", width=2)
    hd.rectangle((12, 141, 227, 179), fill="#ae814f")
    for column in (19, 220):
        hd.line((column, 24, column, 163), fill="#997044", width=3)
    handle.save(a.folder / "handle.png", optimize=True)
    a.material("rope", (1, 1, 1), rough=.9, texture="handle.png")
    full = [(0, 0), (1, 0), (1, 1), (0, 1)]
    a.mesh["rope"].box((0, 0, c + z/2 + hz/2), (hx, hy, hz), face_uv=[full, full, FLAT, FLAT, FLAT, FLAT])
    a.collision("body", (0, 0, c), (x, y, z), 9, condim=4)
    a.collision("handle", (0, 0, c + z/2 + hz/2), (hx, hy, hz), 1, condim=4)
    a.save()


# ------------------------------------------------------------------ fried-snack boxes (look-alike pair)
# Standing paper sleeve (depth x width x height). Lying flat (55 mm tall) it could not be taken with a
# level hand: the gripper's palm housing reaches 66 mm below the TCP and hit the shelf under the box.
SNACK = (.055, .10, .12)


def snack(key, flavour, band, mark):
    x, y, z = SNACK
    a = Asset(key, SNACK, .16, (.55, .01, .0001),
              f"设计标称炸鸡块立式纸袋（55×100×120 mm）装 5 块炸鸡的工程估重；口味：{flavour}。", library=LIB,
              friction_basis="涂布纸盒的设计接触参数，未经实测标定。", origin="geometric centre",
              flavour=flavour, lookalike_group="snack")
    def art(d, w, h):            # the 100 x 120 mm face toward the clerk (portrait)
        d.rectangle((0, 0, w, h), fill="#fbf4e4")
        d.rectangle((0, 0, w, h*.20), fill=band)
        d.text((w/2, h*.10), "金脆鸡块", font=font(50, True), fill="#ffffff", anchor="mm")
        d.ellipse((w*.28, h*.25, w*.72, h*.55), fill="#d89a3c")
        d.rectangle((0, h*.62, w, h), fill="#ffffff")
        d.text((w/2, h*.81), flavour, font=font(110, True), fill=mark, anchor="mm")
    print_png(a.folder, (300, 360), "#fbf4e4", art)
    # Top face: the flavour again, large, for cameras looking down into the case (Codex C3-02: from
    # the robot's own cameras the side print was cut off or in shadow).
    top = Image.new("RGB", (400, 220), band)
    td = ImageDraw.Draw(top)
    td.rectangle((14, 14, 386, 206), fill="#ffffff")
    td.text((200, 110), flavour, font=font(130, True), fill=mark, anchor="mm")
    top.save(a.folder / "top.png", optimize=True)
    a.material("print", (1, 1, 1), rough=.6, texture="print.png")
    a.material("top", (1, 1, 1), rough=.6, texture="top.png")
    a.mesh["print"].box((0, 0, 0), SNACK, face_uv=faces())
    full = [(0, 0), (1, 0), (1, 1), (0, 1)]
    # Keep the print above the base mesh by 0.2 mm and inside the 0.3 mm asset dimension tolerance.
    a.mesh["top"].box((0, 0, z/2 - .0002), (x * .96, y * .96, .0008), face_uv=[FLAT, FLAT, FLAT, FLAT, full, FLAT])
    a.collision("box", (0, 0, 0), SNACK, 1, condim=4)
    a.save()


# ------------------------------------------------------------------ gum bottles and their carton
GUM = (.048, .048, .092)
# Supply carton cut down to a shallow tray (clerks do this at the counter): with 10 cm walls the open
# fingers could not get down beside a 9.2 cm bottle. 3 mm board, 3 cm walls.
CARTON = (.12, .24, .03)        # the bottles stand in a row along Y, 7.5 cm apart


def gum(key, flavour, colour):
    x, y, z = GUM
    a = Asset(key, GUM, .095, (.6, .01, .0001), f"设计标称木糖醇口香糖瓶（48×48×92 mm，约 40 粒）的工程估重；{flavour}味。",
              library=LIB, friction_basis="PP 瓶身的设计接触参数，未经实测标定。", origin="geometric centre",
              flavour=flavour)
    def art(d, w, h):
        d.rectangle((0, 0, w, h), fill=colour)
        d.rectangle((0, h*.30, w, h*.75), fill="#ffffff")
        d.text((w/2, h*.43), "清屿", font=font(40, True), fill=colour, anchor="mm")
        d.text((w/2, h*.62), flavour, font=font(46, True), fill="#222222", anchor="mm")
    print_png(a.folder, (240, 460), colour, art)
    # Cap top printed with the flavour in large type: the head camera looks down on the carton and the
    # rack, and the side print was ~3 px tall there (Codex C3-02).
    cap = Image.new("RGB", (240, 240), colour)
    cd = ImageDraw.Draw(cap)
    cd.ellipse((18, 18, 222, 222), fill="#ffffff")
    cd.text((120, 120), flavour, font=font(84, True), fill=colour, anchor="mm")
    cap.save(a.folder / "cap.png", optimize=True)
    a.material("print", (1, 1, 1), rough=.35, texture="print.png")
    a.material("cap", (.95, .95, .95), rough=.3)
    a.material("cap_print", (1, 1, 1), rough=.3, texture="cap.png")
    a.mesh["print"].box((0, 0, -.006), (x, y, z - .012), face_uv=faces())
    a.mesh["cap"].box((0, 0, z/2 - .006), (x, y, .012))
    full = [(0, 0), (1, 0), (1, 1), (0, 1)]
    a.mesh["cap_print"].box((0, 0, z/2 - .0002), (x * .96, y * .96, .0008), face_uv=[FLAT, FLAT, FLAT, FLAT, full, FLAT])
    a.collision("bottle", (0, 0, 0), GUM, 1, condim=4)
    a.save()


def carton():
    x, y, z = CARTON
    t = .003
    a = Asset("gum_carton", CARTON, .10, (.6, .01, .0001), "设计标称补货纸箱裁成的浅盘（120×240×30 mm，瓦楞纸）。",
              library=LIB, friction_basis="瓦楞纸的设计接触参数，未经实测标定。", origin="geometric centre")
    a.material("board", (.72, .55, .36), rough=.9)
    a.mesh["board"].box((0, 0, -z/2 + t/2), (x, y, t))
    for s in (-1, 1):
        a.mesh["board"].box((s*(x/2 - t/2), 0, 0), (t, y, z))
        a.mesh["board"].box((0, s*(y/2 - t/2), 0), (x - 2*t, t, z))
    a.collision("floor", (0, 0, -z/2 + t/2), (x, y, t), 4, condim=4)
    for s in (-1, 1):
        a.collision(f"wall_x{int(s > 0)}", (s*(x/2 - t/2), 0, 0), (t, y, z), 1, condim=4)
        a.collision(f"wall_y{int(s > 0)}", (0, s*(y/2 - t/2), 0), (x - 2*t, t, z), 1, condim=4)
    a.save()


if __name__ == "__main__":
    bag()
    snack("snack_plain", "原味", "#d4531c", "#b8461a")
    snack("snack_spicy", "香辣", "#c8321e", "#c8321e")
    for key, flavour, colour in (("gum_mint", "薄荷", "#2e9e5b"), ("gum_berry", "蓝莓", "#5b4bb0"),
                                 ("gum_grapefruit", "西柚", "#e2577a")):
        gum(key, flavour, colour)
    carton()
    (LIB / "LICENSE").write_text("Procedural models and prints in this folder: CC0-1.0. Brands are fictional.\n",
                                 encoding="utf-8")
