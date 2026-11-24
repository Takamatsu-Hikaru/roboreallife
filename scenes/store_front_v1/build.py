"""Regenerate the convenience-store front counter scene with python -m scenes.store_front_v1.build.

A Japanese / Chinese convenience-store checkout counter (FamilyMart / 7-Eleven style, reference photos
out/refs/store_front/, notes docs/refs/store-front-reference.md), seen from the clerk's side: the robot
stands behind the counter like a clerk, facing +X toward the customers. On the counter: the register
(POS with clerk and customer screens, card reader, receipt printer), a hot-snack case open toward the
clerk, a two-slot take-out pickup rack, a tiered gum rack and a supply carton. Behind the clerk: the
back wall with numbered product cabinets (fictional goods, no tobacco) and two stacked microwaves.
Beyond the counter: the sales floor with gondolas, a cold-drink door wall and the entrance.
"""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml

from rrl.assets.library import AssetLibrary

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TOP = .90                       # counter top (photos: 0.90-1.00 m; market example 1.00 m)
COUNTER_X = (.40, 1.02)         # clerk-side face and customer-side face of the counter body
COUNTER_Y = (-1.25, 1.55)       # long enough for the register beyond the hot case
# Left to right along the counter, by arm: the right arm works the right half (reaching the middle,
# y ~ -0.06, its elbow dropped into the counter top), the left arm the left half.
PICKUP_Y = (-.50, -.67, -.84)   # the take-out rack's three slots, 0.17 m apart (y -0.89 was out of reach)
PICKUP_CODES = ("0415", "0417", "0420")
PICKUP_X = .72                  # slot centre line; bags stand sideways (0.22 m along X, 0.095 m along Y).
                                # A level hand needs the pre-grasp 0.55 m out: at 0.58 the bag was too close (r3).
SLOT_HALF = (.135, .081)        # slot interior half sizes (x, y)
BAG_YS = (-.34, -.30, -.26)     # where the bag stands before (its 0.095 m gusset along Y). Turned 8 deg
                                # it spans +-0.063 m in y; the rack's base tray starts at y -0.411 (at
                                # -0.36 the bag stood on its edge and lip, admit reset check).
# Left half, left arm (level hand reach at 0.97 m, tools/reach_dual): y 0.15-0.75 for x >= 0.58.
HOT_CASE = (.76, .64)           # hot-snack case centre; its open clerk side faces -X (case spans x 0.56-0.96,
                                # y 0.36-0.92); the side walls run full height, so a box leaves through the front
SNACK_X = .61                   # standing snack sleeves near the front of the lower tier (tier from x 0.57)
SNACK_YS = (.48, .63, .78)      # 0.15 m apart: the open jaws span +-0.095 m around the TCP
SNACK_TRAY = (.47, .63)         # serving tray in front of the hot case's open side: the sleeve comes straight
                                # out and down. Beside the case (y 0.26) the carry clipped the case's side
                                # wall or left the left hand's reach (y <= 0.30 at 1.06 m).
SNACK_TRAY_HALF = (.09, .09)    # rims clear of the jaws around a centred sleeve
POS_XY = (.62, 1.22)            # register at the left end (set dressing, out of both arms' reach)
# Middle, right arm (pitched-80 reach at 1.0-1.07 m: x 0.42-0.70 for y -0.10..0.06).
GUM_RACK = (.66, -.02)          # gum rack centre; slots at y -0.10, -0.02, 0.06
GUM_FLAVOURS = (("gum_mint", "薄荷"), ("gum_berry", "蓝莓"), ("gum_grapefruit", "西柚"))
CARTON_XY = (.49, -.02)         # supply tray with the three gum bottles in a row along Y
# Bottle spots along Y (relative to the tray centre). Along X, 6 cm apart, the pitched hand's palm
# housing (+-6.6 cm, its trailing edge level with the TCP) swept the neighbours' caps (g1).
GUM_YS = (-.075, 0., .075)
STATES = [f"counter_{i:02d}" for i in range(1, 11)]


def numbers(values):
    return " ".join(f"{v:.6g}" for v in values)


def box(parent, name, pos, half, material, *, collision=False, quat=None, group=None):
    geom = ET.SubElement(parent, "geom", name=name, type="box", pos=numbers(pos), size=numbers(half),
                         material=material, contype=str(int(collision)), conaffinity=str(int(collision)))
    if quat is not None:
        geom.set("quat", numbers(quat))
    if group is not None:
        geom.set("group", str(group))
    return geom


def label_png(path, text, sub, bg="#ffffff", ink="#1d1d1d", size=(320, 120), mirror=False):
    from PIL import Image, ImageDraw, ImageFont
    import os
    fp = os.environ.get("RRL_FONT_BOLD", "C:/Windows/Fonts/msyhbd.ttc")
    im = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, size[0] - 1, size[1] - 1), outline="#8a8a8a", width=3)
    d.text((size[0] / 2, size[1] * .40), text, font=ImageFont.truetype(fp, int(size[1] * .38)), fill=ink, anchor="mm")
    if sub:
        d.text((size[0] / 2, size[1] * .80), sub, font=ImageFont.truetype(fp, int(size[1] * .18)), fill="#555555", anchor="mm")
    if mirror:          # a box's -X face shows its texture mirrored (seen on the tilted tags)
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    im.save(path, optimize=True)


def sign(world, assets, name, pos, size, file, quat=None):
    """A printed card: thin box whose -X face (toward the clerk) shows the texture."""
    ET.SubElement(assets, "texture", name=name, type="2d", file=file)
    ET.SubElement(assets, "material", name=name, texture=name, roughness=".6")
    g = box(world, name, pos, (.0015, size[0] / 2, size[1] / 2), name, quat=quat)
    return g


def finishes(asset):
    from PIL import Image
    # Polished 600 mm floor tiles: ambientCG Tiles107 (CC0), converted to PNG (MuJoCo reads PNG).
    floor = REPO / "assets/third_party/ambientcg_tiles107"
    for role, file in (("rgb", "color.jpg"), ("roughness", "roughness.jpg"), ("normal", "normalgl.jpg")):
        Image.open(floor / file).convert("RGB").save(HERE / f"floor_{role}.png", optimize=True)
        ET.SubElement(asset, "texture", name=f"sf_floor_{role}", type="2d", file=f"floor_{role}.png")
    # Roughness 0.25 mirrored the dark surroundings and the floor rendered near black (first draft).
    # The texture holds 8 x 8 tiles: 0.208 repeats per metre gives 0.60 m tiles. Its roughness map makes
    # the glazed tiles near-mirrors that reflect the dark surroundings (tiles rendered black, grout
    # white), so only colour and normal are used, with a uniform 0.55 roughness.
    mat = ET.SubElement(asset, "material", name="sf_floor", rgba=".97 .96 .93 1", roughness=".55",
                        texrepeat=".208 .208", texuniform="true")
    for role in ("rgb", "normal"):
        ET.SubElement(mat, "layer", role=role, texture=f"sf_floor_{role}")
    for name, rgb, rough, metal in (
        ("sf_wall", (.95, .95, .93), .8, 0), ("sf_ceiling", (.97, .97, .96), .9, 0),
        ("sf_counter_front", (.33, .22, .14), .55, 0), ("sf_counter_top", (.88, .86, .80), .35, 0),
        ("sf_counter_body", (.92, .92, .90), .5, 0), ("sf_kick", (.15, .15, .16), .6, 0),
        ("sf_pos", (.12, .13, .14), .35, .2), ("sf_pos_light", (.85, .86, .87), .4, .1),
        ("sf_glass", (.85, .92, .95, .25), .05, 0), ("sf_steel", (.72, .74, .76), .3, .8),
        ("sf_warm_light", (1., .78, .45), .3, 0), ("sf_rack", (.94, .94, .93), .4, .3),
        ("sf_brand_green", (.10, .55, .32), .5, 0), ("sf_brand_blue", (.10, .35, .70), .5, 0),
        ("sf_led", (.96, .98, 1.), .3, 0), ("sf_cabinet", (.18, .18, .20), .5, .1),
        ("sf_tray", (.20, .45, .30), .5, 0), ("sf_goods_a", (.85, .30, .25), .6, 0),
        ("sf_goods_b", (.95, .80, .30), .6, 0), ("sf_goods_c", (.30, .55, .85), .6, 0),
        ("sf_goods_d", (.92, .92, .88), .6, 0),
    ):
        rgba = rgb if len(rgb) == 4 else (*rgb, 1)
        mat = ET.SubElement(asset, "material", name=name, rgba=numbers(rgba), roughness=str(rough), metallic=str(metal))
        if name in ("sf_led", "sf_warm_light"):
            mat.set("emission", ".9")


def room(world):
    """10 x 8 m shop: floor, walls, ceiling with LED troffers."""
    box(world, "sf_floor", (2.0, 0, -.004), (5.0, 4.0, .005), "sf_floor", group=2)
    for name, pos, half in (("sf_wall_back", (-1.0, 0, 1.4), (.05, 4.0, 1.4)), ("sf_wall_front", (7.0, 0, 1.4), (.05, 4.0, 1.4)),
                            ("sf_wall_left", (2.0, 4.0, 1.4), (5.0, .05, 1.4)), ("sf_wall_right", (2.0, -4.0, 1.4), (5.0, .05, 1.4))):
        box(world, name, pos, half, "sf_wall")
    box(world, "sf_ceiling", (2.0, 0, 2.85), (5.0, 4.0, .03), "sf_ceiling")
    # Brand band above the back counter (green / blue stripes, fictional chain colours).
    box(world, "sf_band_green", (-.945, 0, 2.30), (.004, 4.0, .05), "sf_brand_green")
    box(world, "sf_band_blue", (-.945, 0, 2.20), (.004, 4.0, .05), "sf_brand_blue")
    for i, x in enumerate((.6, 2.4, 4.2, 6.0)):
        for j, y in enumerate((-2.4, -.8, .8, 2.4)):
            box(world, f"sf_troffer_{i}_{j}", (x, y, 2.815), (.30, .30, .01), "sf_led")


def counter(world, assets):
    x0, x1 = COUNTER_X
    y0, y1 = COUNTER_Y
    xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    # Body (contact), top slab (contact), wood-grain customer front, black kick plinth.
    box(world, "sf_counter_body", (xc, yc, (TOP - .03) / 2), (hx, hy, (TOP - .03) / 2), "sf_counter_body", collision=True)
    box(world, "sf_counter_top", (xc - .03, yc, TOP - .015), (hx + .05, hy + .02, .015), "sf_counter_top", collision=True)
    box(world, "sf_counter_front", (x1 + .006, yc, (TOP - .03) / 2 + .05), (.006, hy, (TOP - .03) / 2 - .05), "sf_counter_front")
    box(world, "sf_counter_kick", (x1 - .02, yc, .05), (.02, hy, .05), "sf_kick")
    # Clerk-side under-counter shelf openings (dark recesses).
    for i, y in enumerate(np.linspace(y0 + .3, y1 - .3, 4)):
        box(world, f"sf_counter_shelf_{i}", (x0 - .002, y, .45), (.002, .22, .25), "sf_cabinet")


def pos_terminal(world, assets):
    """Register (POS_XY): base unit, clerk screen (tilted to the clerk), customer screen (to the customer),
    card reader, receipt printer, handheld scanner."""
    x, y = POS_XY
    box(world, "sf_pos_base", (x, y, TOP + .05), (.20, .22, .05), "sf_pos_light", collision=True)
    box(world, "sf_pos_drawer", (x - .205, y, TOP + .04), (.004, .18, .03), "sf_pos")
    # Clerk screen on a stem, facing -X.
    box(world, "sf_pos_stem", (x - .05, y, TOP + .16), (.02, .03, .06), "sf_pos")
    q = (np.cos(np.radians(-10)/2), 0, np.sin(np.radians(-10)/2), 0)
    box(world, "sf_pos_screen", (x - .07, y, TOP + .32), (.015, .11, .17), "sf_pos", quat=q)
    label_png(HERE / "pos_screen.png", "合计 ¥ 28.60", "商品 3 件 · 会员积分 +28", bg="#e8f1f6", ink="#16324a", size=(300, 460))
    sign(world, assets, "sf_pos_ui", (x - .0865, y, TOP + .32), (.20, .31), "pos_screen.png", quat=q)
    # Customer screen facing +X.
    box(world, "sf_pos_cust", (x + .12, y, TOP + .30), (.012, .10, .14), "sf_pos")
    box(world, "sf_card_reader", (x + .16, y - .17, TOP + .06), (.03, .045, .06), "sf_pos")
    box(world, "sf_printer", (x - .02, y + .17, TOP + .045), (.07, .06, .045), "sf_pos_light")


def hot_case(world, assets):
    """Hot-snack warmer (about 0.9 x 0.41 x 0.54 m reduced to 0.56 m wide here): glass front to the
    customer, open shelves to the clerk, warm light; three tiers tilted 9 degrees toward the customer."""
    x, y = HOT_CASE
    w, d, h = .56, .40, .52
    base = TOP
    box(world, "sf_hot_base", (x, y, base + .02), (d / 2, w / 2, .02), "sf_steel", collision=True)
    box(world, "sf_hot_roof", (x, y, base + h - .02), (d / 2, w / 2, .02), "sf_steel", collision=True)
    for s in (-1, 1):
        box(world, f"sf_hot_side_{int(s > 0)}", (x, y + s * (w / 2 - .01), base + h / 2), (d / 2, .01, h / 2), "sf_steel", collision=True)
    box(world, "sf_hot_glass", (x + d / 2 - .005, y, base + h / 2), (.004, w / 2 - .02, h / 2 - .04), "sf_glass")
    box(world, "sf_hot_lamp", (x, y, base + h - .045), (d / 2 - .03, w / 2 - .03, .004), "sf_warm_light")
    # Upper tier 0.26 m up: a level hand holding a 0.12 m sleeve 8 cm above its base has its palm housing
    # 6.6 cm above the TCP.
    for i, z in enumerate((.04, .26)):
        box(world, f"sf_hot_tier_{i}", (x, y, base + z), (d / 2 - .01, w / 2 - .02, .005), "sf_steel", collision=True)
    label_png(HERE / "hot_card.png", "炸物", "原味 · 香辣  ¥ 9.80", bg="#fff3e0", ink="#b8461a")
    sign(world, assets, "sf_hot_card", (x + d / 2 + .004, y, base + h + .04), (.24, .09), "hot_card.png")


def pickup_rack(world, assets):
    """Take-out pickup rack on the counter: a base tray with a back wall and dividers, two labelled slots."""
    x = PICKUP_X
    hx, hy = SLOT_HALF
    y0, y1 = PICKUP_Y[0] + hy + .004, PICKUP_Y[-1] - hy - .004
    yc, half = (y0 + y1) / 2, (y0 - y1) / 2 + .004
    box(world, "sf_pickup_base", (x, yc, TOP + .006), (hx, half, .006), "sf_rack", collision=True)
    box(world, "sf_pickup_back", (x + hx + .005, yc, TOP + .10), (.005, half, .10), "sf_rack", collision=True)
    # Low 2 cm lips between and beside the slots: the hand holding a bag goes down into the slot, so
    # full-height dividers would be in the way (real pickup racks often mark slots only).
    edges = [PICKUP_Y[0] + hy + .004] + [(a + b) / 2 for a, b in zip(PICKUP_Y, PICKUP_Y[1:])] + [PICKUP_Y[-1] - hy - .004]
    for i, y in enumerate(edges):
        box(world, f"sf_pickup_div_{i}", (x, y, TOP + .022), (hx, .004, .01), "sf_rack", collision=True)
    # Number cards tilted back toward the robot's head (upright they were cut off or hidden by the
    # rack's edge in the wrist views, Codex C3-02).
    tilt = (np.cos(np.radians(50) / 2), 0, np.sin(np.radians(50) / 2), 0)
    for i, (y, code) in enumerate(zip(PICKUP_Y, PICKUP_CODES)):
        label_png(HERE / f"pickup_{code}.png", code, "外卖取餐", bg="#ffffff", ink="#2f6a3b", mirror=True)
        sign(world, assets, f"sf_pickup_tag_{i}", (x - hx - .03, y, TOP + .022), (.12, .045), f"pickup_{code}.png", quat=tilt)


def gum_rack(world, assets):
    """Three-slot tiered gum rack (impulse display) with flavour tags facing the clerk."""
    x, y = GUM_RACK
    box(world, "sf_gum_base", (x, y, TOP + .006), (.06, .12, .006), "sf_rack", collision=True)
    # Dividers 4 cm high: open fingers closing across the slot pass over them when a bottle is set down
    # (6 cm walls were in the way of the pads).
    for i, dy in enumerate((-.08, 0, .08)):
        box(world, f"sf_gum_div_{i}", (x, y + dy - .04, TOP + .022), (.06, .003, .02), "sf_rack", collision=True)
    box(world, "sf_gum_div_end", (x, y + .12, TOP + .022), (.06, .003, .02), "sf_rack", collision=True)
    # Price tags tilted 55 deg back to face the robot's head and twice as large: upright 24 mm cards at
    # counter height were unreadable from the head camera (Codex C3-02).
    tilt = (np.cos(np.radians(55) / 2), 0, np.sin(np.radians(55) / 2), 0)
    for i, (dy, (_, flavour)) in enumerate(zip((-.08, 0, .08), GUM_FLAVOURS)):
        label_png(HERE / f"gum_tag_{i}.png", flavour, "清屿木糖醇 ¥ 12.80", bg="#ffffff", size=(320, 180), mirror=True)
        sign(world, assets, f"sf_gum_tag_{i}", (x - .085, y + dy, TOP + .018), (.074, .042), f"gum_tag_{i}.png", quat=tilt)


def snack_tray(world):
    """Serving tray for hot snacks beside the hot case: 4 mm floor, 8 mm rims (a box is set down into
    it with a level hand whose fingers reach a little below the box's mid-height)."""
    x, y = SNACK_TRAY
    hx, hy = SNACK_TRAY_HALF
    box(world, "sf_snack_tray", (x, y, TOP + .002), (hx, hy, .002), "sf_tray", collision=True)
    for s in (-1, 1):
        box(world, f"sf_snack_tray_rim_x{int(s > 0)}", (x + s * (hx - .003), y, TOP + .008), (.003, hy, .004), "sf_tray", collision=True)
        box(world, f"sf_snack_tray_rim_y{int(s > 0)}", (x, y + s * (hy - .003), TOP + .008), (hx - .006, .003, .004), "sf_tray", collision=True)


def back_wall(world):
    """Behind the clerk: numbered product cabinets (fictional goods) and stacked microwaves."""
    for i, y in enumerate(np.linspace(-1.4, 1.4, 5)):
        box(world, f"sf_back_cab_{i}", (-.78, y, 1.65), (.12, .27, .50), "sf_cabinet")
        for r in range(6):
            for c in range(5):
                mat = ("sf_goods_a", "sf_goods_b", "sf_goods_c", "sf_goods_d")[(r + c + i) % 4]
                box(world, f"sf_back_goods_{i}_{r}_{c}", (-.66, y - .21 + c * .105, 1.22 + r * .155), (.004, .045, .06), mat)
    box(world, "sf_back_counter", (-.70, 0, .45), (.20, 1.6, .45), "sf_counter_body")
    for k, z in enumerate((1.06, 1.36)):
        box(world, f"sf_microwave_{k}", (-.66, -1.0, z), (.20, .24, .14), "sf_pos_light")
        box(world, f"sf_microwave_door_{k}", (-.455, -1.03, z), (.004, .17, .11), "sf_pos")


def sales_floor(world):
    """Gondolas with goods and the cold-drink door wall on the customer side (set dressing)."""
    for g, y in enumerate((-1.8, .0, 1.8)):
        box(world, f"sf_gondola_{g}", (3.2, y, .70), (.30, .55, .70), "sf_rack")
        for r in range(4):
            for c in range(6):
                mat = ("sf_goods_a", "sf_goods_b", "sf_goods_c", "sf_goods_d")[(r * 2 + c + g) % 4]
                box(world, f"sf_gondola_goods_{g}_{r}_{c}", (2.89, y - .45 + c * .18, .25 + r * .35), (.01, .08, .11), mat)
    for k in range(8):
        y = -2.6 + k * .74
        box(world, f"sf_cold_frame_{k}", (5.40, y, 1.0), (.05, .37, 1.0), "sf_steel")
        box(world, f"sf_cold_glass_{k}", (5.34, y, 1.0), (.004, .34, .92), "sf_glass")
        box(world, f"sf_cold_led_{k}", (5.33, y + .33, 1.0), (.003, .008, .90), "sf_led")


def lights(world):
    for i, (x, y) in enumerate(((.6, -.8), (.6, .8), (2.4, 0.), (4.2, -1.6), (4.2, 1.6))):
        ET.SubElement(world, "light", name=f"troffer_{i}", pos=numbers((x, y, 2.78)), dir="0 0 -1", type="spot",
                      diffuse=".55 .56 .58", specular=".1 .1 .1", intensity="320000", cutoff="80", exponent="2",
                      bulbradius=".3", castshadow=str(i < 2).lower())
    for i, (x, y) in enumerate(((-.4, 0.), (2.4, -2.4), (2.4, 2.4), (5.5, 0.))):
        ET.SubElement(world, "light", name=f"gi_fill_{i}", pos=numbers((x, y, 2.6)), dir="0 0 -1", type="spot",
                      diffuse=".34 .34 .35", specular="0 0 0", intensity="260000", cutoff="88", exponent="1", castshadow="false")
    ET.SubElement(world, "light", name="gi_bounce", pos="1.5 0 1.0", dir="0 0 1", type="spot", diffuse=".25 .25 .25",
                  specular="0 0 0", intensity="400000", cutoff="88", exponent="1", castshadow="false")
    # Warm light inside the hot case.
    x, y = HOT_CASE
    ET.SubElement(world, "light", name="hot_case_lamp", pos=numbers((x, y, TOP + .46)), dir="0 0 -1", type="spot",
                  diffuse=".9 .65 .35", specular="0 0 0", intensity="12000", cutoff="70", exponent="1", castshadow="false")


def camera(world, name, eye, look, fovy):
    eye, look = np.asarray(eye, float), np.asarray(look, float)
    f = look - eye
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r)
    u = np.cross(r, f); u /= np.linalg.norm(u)
    ET.SubElement(world, "camera", name=name, pos=numbers(eye), xyaxes=numbers((*r, *u)), fovy=str(fovy))


def build():
    lib = AssetLibrary(REPO / "assets/store_front")
    scene = ET.Element("mujoco", model="store_front_v1")
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    finishes(assets)
    room(world)
    counter(world, assets)
    pos_terminal(world, assets)
    hot_case(world, assets)
    pickup_rack(world, assets)
    gum_rack(world, assets)
    snack_tray(world)
    back_wall(world)
    sales_floor(world)
    lights(world)
    objects = []

    def place(asset, name, pos, *, yaw=0):
        lib.place(scene, asset, name, pos, dynamic=True, yaw=yaw, file_base=HERE)
        half = (np.array(lib.meta(asset)["dimensions_m"]) / 2).round(5).tolist()
        objects.append(dict(name=name, half_extents=half))

    bag = lib.meta("takeout_bag")["dimensions_m"]
    # Standing sideways: its 0.22 m width along X, the 0.095 m gusset along Y, order sticker toward the clerk.
    place("takeout_bag", "takeout_bag", (.70, BAG_YS[1], TOP + bag[2] / 2), yaw=90)   # bounding-box centre
    snack = lib.meta("snack_plain")["dimensions_m"]
    snack_z = TOP + .04 + .005 + snack[2] / 2                  # on the lower tier
    snacks = (("snack_plain", "snack_plain_a"), ("snack_spicy", "snack_spicy"), ("snack_plain", "snack_plain_b"))
    for (key, name), y in zip(snacks, SNACK_YS):
        place(key, name, (SNACK_X, y, snack_z))
    carton = lib.meta("gum_carton")["dimensions_m"]
    cx, cy = CARTON_XY
    place("gum_carton", "gum_carton", (cx, cy, TOP + carton[2] / 2))
    gum = lib.meta("gum_mint")["dimensions_m"]
    gum_z = TOP + .003 + gum[2] / 2                             # on the tray's 3 mm floor
    for (key, _), dy in zip(GUM_FLAVOURS, GUM_YS):
        place(key, key, (cx, cy + dy, gum_z))

    camera(world, "overview", (-.6, -1.3, 1.9), (.7, .1, .95), 60)
    camera(world, "review_clerk", (-.55, .0, 1.75), (.70, .0, .95), 66)
    camera(world, "review_customer", (2.2, -.4, 1.55), (.6, .1, 1.0), 60)
    camera(world, "review_floor", (5.8, 3.0, 2.2), (1.5, -.5, .8), 66)
    camera(world, "review_top", (.45, .0, 2.6), (.65, .0, .5), 80)

    region = lambda lo, hi: {"min": np.round(lo, 5).tolist(), "max": np.round(hi, 5).tolist()}
    regions, surfaces = {}, {}
    hx, hy = SLOT_HALF
    for y, code in zip(PICKUP_Y, PICKUP_CODES):
        # Slot interior between the lips (4 mm thick) and up to the back wall; the base tray (top at
        # TOP + 0.012) is the floor, so set-down and drop heights are measured from it (2 mm tolerance).
        regions[f"slot_{code}"] = region([PICKUP_X - hx, y - hy, TOP + .010], [PICKUP_X + hx, y + hy, TOP + .45])
        regions[f"slot_{code}_floor"] = region([PICKUP_X - hx, y - hy, TOP - .03], [PICKUP_X + hx, y + hy, TOP + .011])
        surfaces[f"slot_{code}_floor"] = "sf_pickup_base"
    # Serving tray: interior inside the 6 mm rims, floor top at TOP + 0.004.
    tx, ty = SNACK_TRAY
    thx, thy = SNACK_TRAY_HALF[0] - .006, SNACK_TRAY_HALF[1] - .006
    regions["snack_tray"] = region([tx - thx, ty - thy, TOP + .002], [tx + thx, ty + thy, TOP + .20])
    regions["snack_tray_floor"] = region([tx - thx, ty - thy, TOP - .03], [tx + thx, ty + thy, TOP + .003])
    surfaces["snack_tray_floor"] = "sf_snack_tray"
    # Gum slots between the dividers (3 mm half thickness) on the rack base (top at TOP + 0.012).
    gx, gy = GUM_RACK
    for (key, _), dy in zip(GUM_FLAVOURS, (-.08, 0, .08)):
        regions[f"slot_{key}"] = region([gx - .057, gy + dy - .037, TOP + .010], [gx + .057, gy + dy + .037, TOP + .25])
        regions[f"slot_{key}_floor"] = region([gx - .057, gy + dy - .037, TOP - .03], [gx + .057, gy + dy + .037, TOP + .011])
        surfaces[f"slot_{key}_floor"] = "sf_gum_base"

    def pose(x, y, z, yaw_deg):
        h = np.radians(yaw_deg) / 2
        return [round(float(v), 6) for v in (x, y, z, np.cos(h), 0., 0., np.sin(h))]

    # Hot-snack task: the row's shift and turn must not reveal where the spicy sleeve is (Codex C3-01:
    # with shift and turn tied to the spot, the left wrist's first frame picked the slot in 9/10
    # states). Each row geometry carries the spicy sleeve in all three spots (states 1-9); state 10
    # adds a fourth geometry. Every sleeve gets the same pose offsets, so the row looks alike whatever
    # the flavour order.
    hot_states = {}
    geometries = ((-.01, -4), (0., 4), (.01, 0), (0., -4))
    for i, state in enumerate(STATES):
        spot = (i + i // 3) % 3                       # each geometry: spots 0,1,2 in a rotated order
        order = [n for _, n in snacks if n != "snack_spicy"]
        names = order[:spot] + ["snack_spicy"] + order[spot:]
        dx, dyaw = geometries[i // 3]
        hot_states[state] = {n: pose(SNACK_X + dx, y, snack_z, dyaw) for n, y in zip(names, SNACK_YS)}
    # Gum task: the six orders of the three flavours in the tray, then four with the tray row shifted.
    from itertools import permutations
    gum_states = {}
    for i, state in enumerate(STATES):
        order = list(permutations([k for k, _ in GUM_FLAVOURS]))[i % 6]
        dx = 0. if i < 6 else (.01, -.01)[i % 2]       # states 7-10 repeat orders 1-4, row shifted
        dyaw = (-4, 0, 4)[i % 3]
        gum_states[state] = {k: pose(cx + dx, cy + dy, gum_z, dyaw) for k, dy in zip(order, GUM_YS)}
    # Between the carton (y <= 0.04) and the pickup rack's base tray (y <= -0.411).
    bag_slots = [[x, y, TOP] for x in (.68, .72) for y in BAG_YS]
    # Each task starts with the head turned to its work area (head_joint1, + = left): looking straight
    # ahead the head camera saw only the gum rack, not the pickup rack or the hot case (review sf_v3).
    layouts = {
        "layout.yaml": ("take-out bag", {"objects": ["takeout_bag"], "slots": bag_slots, "yaw_deg": 8}, (-.75, .28)),
        "layout_hot.yaml": ("hot snack", {"states": hot_states}, (.80, .22)),
        "layout_gum.yaml": ("gum restock", {"states": gum_states}, (0., .45)),
    }
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(HERE / "scene.xml", encoding="utf-8", xml_declaration=True)
    for file, (what, layout, (head_yaw, head_pitch)) in layouts.items():
        config = dict(
            # Standing taller than in the pharmacy (shoulders 1.16 m instead of 0.96 m): with the pharmacy
            # posture the forearm dipped into the 0.90 m counter top whenever the hand worked level above it.
            initial_joints={"leg_joint1": .60, "leg_joint2": 1.20, "leg_joint3": .60, "head_joint1": head_yaw,
                            "head_joint2": head_pitch},
            cameras={"head": {"mount": {"fovy": 60}}},
            layout=layout,
            objects=objects,
            regions=regions,
            surfaces=surfaces,
            counter={"top_m": TOP, "pickup_xy_m": [[PICKUP_X, y] for y in PICKUP_Y], "pickup_codes": list(PICKUP_CODES),
                     "hot_case_xy_m": list(HOT_CASE), "snack_tray_xy_m": list(SNACK_TRAY),
                     "gum_rack_xy_m": list(GUM_RACK),
                     "gum_slots": {k: [GUM_RACK[0], round(GUM_RACK[1] + dy, 4)] for (k, _), dy in zip(GUM_FLAVOURS, (-.08, 0, .08))}},
        )
        (HERE / file).write_text(f"# Store front counter (clerk side), {what} layout. Generated by scenes/store_front_v1/build.py.\n"
                                 + yaml.safe_dump(config, sort_keys=False, default_flow_style=None, allow_unicode=True),
                                 encoding="utf-8")


if __name__ == "__main__":
    build()
