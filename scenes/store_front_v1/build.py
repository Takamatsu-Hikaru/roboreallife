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

from assets.build.common import Mesh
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
TROFFER_COLUMNS = (.60, 2.40, 4.20, 6.00)
TROFFER_ROWS = (-2.55, -.85, .85, 2.55)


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
    from PIL import Image, ImageDraw, ImageOps
    # Polished 600 mm floor tiles: ambientCG Tiles107 (CC0), converted to PNG (MuJoCo reads PNG).
    floor = REPO / "assets/third_party/ambientcg_tiles107"
    for role, file in (("rgb", "color.jpg"), ("roughness", "roughness.jpg"), ("normal", "normalgl.jpg")):
        Image.open(floor / file).convert("RGB").save(HERE / f"floor_{role}.png", optimize=True)
        ET.SubElement(asset, "texture", name=f"sf_floor_{role}", type="2d", file=f"floor_{role}.png")
    # Roughness 0.25 mirrored the dark surroundings and the floor rendered near black (first draft).
    # The texture holds 8 x 8 tiles: 0.208 repeats per metre gives 0.60 m tiles. Its roughness map makes
    # the glazed tiles near-mirrors that reflect the dark surroundings (tiles rendered black, grout
    # white), so only colour and normal are used, with a satin finish under the window light.
    mat = ET.SubElement(asset, "material", name="sf_floor", rgba=".96 .97 .99 1", roughness=".60",
                        texrepeat=".208 .208", texuniform="true")
    for role in ("rgb", "normal"):
        ET.SubElement(mat, "layer", role=role, texture=f"sf_floor_{role}")
    for name, rgb, rough, metal in (
        ("sf_wall", (.95, .95, .93), .8, 0), ("sf_ceiling", (.97, .97, .96), .9, 0),
        ("sf_counter_top", (.97, .97, .97), .47, 0),
        ("sf_counter_body", (.92, .92, .90), .5, 0), ("sf_kick", (.15, .15, .16), .6, 0),
        ("sf_pos", (.12, .13, .14), .35, .2), ("sf_pos_light", (.85, .86, .87), .4, .1),
        ("sf_steel", (.68, .71, .73), .68, .30),
        ("sf_hot_glass_mat", (.88, .95, .94, .16), .12, 0),
        ("sf_hot_gasket", (.26, .33, .34), .74, .08),
        ("sf_warm_light", (1., .78, .45), .3, 0), ("sf_rack", (.94, .94, .93), .56, .15),
        ("sf_brand_green", (.10, .55, .32), .5, 0), ("sf_brand_blue", (.10, .35, .70), .5, 0),
        ("sf_troffer_diffuser", (1., .86, .69), .43, 0), ("sf_cold_diffuser", (.77, .88, 1.), .40, 0),
        ("sf_cabinet", (.18, .18, .20), .5, .1),
        ("sf_tray", (.20, .45, .30), .5, 0),
        ("sf_frame", (.28, .30, .30), .55, .1), ("sf_walkway", (.57, .58, .55), .90, 0),
        ("sf_asphalt", (.31, .34, .34), .96, 0), ("sf_leaf", (.26, .40, .28), .94, 0),
        ("sf_entry_mat", (.19, .22, .21), .96, 0), ("sf_sill", (.70, .70, .64), .74, 0),
        ("sf_storefront_glass", (.70, .83, .82, .14), .49, 0),
        ("sf_exterior_sky", (.78, .88, .97), .92, 0),
        ("sf_street_plaster", (.69, .68, .61), .85, 0), ("sf_street_glass", (.32, .40, .43), .35, .10),
    ):
        rgba = rgb if len(rgb) == 4 else (*rgb, 1)
        mat = ET.SubElement(asset, "material", name=name, rgba=numbers(rgba), roughness=str(rough), metallic=str(metal))
        if name in ("sf_troffer_diffuser", "sf_cold_diffuser", "sf_warm_light", "sf_exterior_sky"):
            mat.set("emission", ".96" if name == "sf_exterior_sky" else ".9")

    # Crop one grout-free patch of CC0 terrazzo and grade it as fine, satin solid surface.
    terrazzo = Image.open(REPO / "assets/third_party/terrazzo_tiles/diff.jpg").convert("L")
    chips = ImageOps.autocontrast(terrazzo.crop((20, 20, 236, 236)), cutoff=2)
    slab = ImageOps.colorize(chips, "#e0ddd5", "#f8f6ef")
    slab.save(HERE / "counter_solid_surface.png", optimize=True)
    ceiling = Image.new("RGB", (256, 256), "#f0f0ed")
    draw = ImageDraw.Draw(ceiling)
    draw.rectangle((0, 0, 255, 255), outline="#d1d0cb", width=2)
    draw.rectangle((2, 2, 253, 253), outline="#e2e2dc", width=1)
    ceiling.save(HERE / "ceiling_panel.png", optimize=True)
    for material, file, repeat in (("sf_counter_top", "counter_solid_surface.png", "3.1 3.1"),
                                   ("sf_ceiling", "ceiling_panel.png", "1.67 1.67")):
        ET.SubElement(asset, "texture", name=material, type="2d", file=file, colorspace="sRGB")
        surface = asset.find(f"material[@name='{material}']")
        surface.set("texture", material)
        surface.set("texrepeat", repeat)
        surface.set("texuniform", "true")


def storefront(world):
    """Side glazing and a double entrance in the visual-only shell."""
    y = -4.0
    window_left, entry_left, entry_right = -.45, 3.15, 5.27
    head, sill = 2.54, .44
    for name, lo, hi in (("left", -3., window_left), ("right", entry_right, 7.)):
        box(world, f"sf_storefront_wall_{name}", ((lo + hi) / 2, y, 1.4),
            ((hi - lo) / 2, .05, 1.4), "sf_wall")
    box(world, "sf_storefront_header", ((window_left + entry_right) / 2, y, (2.8 + head) / 2),
        ((entry_right - window_left) / 2, .05, (2.8 - head) / 2), "sf_wall")
    box(world, "sf_storefront_kneewall", ((window_left + entry_left) / 2, y, sill / 2),
        ((entry_left - window_left) / 2, .05, sill / 2), "sf_wall")
    box(world, "sf_storefront_sill", ((window_left + entry_left) / 2, y, sill + .012),
        ((entry_left - window_left) / 2, .076, .017), "sf_sill")
    mullions = (window_left, .75, 1.95, entry_left, 4.21, entry_right)
    for i, x in enumerate(mullions):
        bottom = sill if i < 3 else 0
        box(world, f"sf_storefront_mullion_{i}", (x, y, (head + bottom) / 2),
            (.025, .051, (head - bottom) / 2), "sf_frame")
    for i, (lo, hi) in enumerate(zip(mullions, mullions[1:])):
        x, width = (lo + hi) / 2, (hi - lo) / 2 - .025
        bottom = sill if i < 3 else .065
        for z in (bottom, head):
            box(world, f"sf_storefront_rail_{i}_{z}", (x, y, z), (width, .045, .021), "sf_frame")
        # Clear glazing is represented by its safety band. The clear opening lets both renderers
        # cast the directional light and its mullion shadows through the facade.
        box(world, f"sf_storefront_glass_band_{i}", (x, y, 1.18), (width, .002, .034), "sf_storefront_glass")
        if i >= 3:
            handle = hi - .080 if i == 3 else lo + .080
            box(world, f"sf_storefront_pull_{i}", (handle, y + .075, 1.04), (.013, .016, .22), "sf_frame")
    box(world, "sf_storefront_mat", (4.21, -3.69, .003), (1.03, .27, .003), "sf_entry_mat")
    box(world, "sf_storefront_walkway", (1.6, -5.58, -.017), (10.3, 1.58, .025), "sf_walkway")
    box(world, "sf_storefront_road", (1.6, -9.20, -.020), (10.3, 2.04, .025), "sf_asphalt")
    box(world, "sf_storefront_farwalk", (1.6, -12.67, -.017), (10.3, 1.43, .025), "sf_walkway")
    for i, outer_y in enumerate((-7.16, -11.24)):
        box(world, f"sf_storefront_curb_{i}", (1.6, outer_y, .056), (10.3, .076, .049), "sf_sill")
    for i, x in enumerate((-3.16, -.78, 1.60, 3.98, 6.36)):
        box(world, f"sf_storefront_paving_joint_{i}", (x, -5.54, .009), (.005, 1.53, .001), "sf_asphalt")
    box(world, "sf_storefront_planter", (2.83, -10.74, .20), (.88, .32, .21), "sf_sill")
    for i, (x, z, r) in enumerate(((2.23, .47, .28), (2.60, .56, .34), (2.96, .51, .30), (3.42, .45, .26))):
        ET.SubElement(world, "geom", name=f"sf_storefront_shrub_{i}", type="ellipsoid",
                      pos=numbers((x, -10.74, z)), size=numbers((r, r * .82, r * .91)),
                      material="sf_leaf", contype="0", conaffinity="0")
    # A low facade across the pedestrian setback gives the glass a real exterior depth cue.
    far_y = -13.66
    box(world, "sf_storefront_street_facade", (1.65, far_y, 1.12), (5.65, .12, 1.12), "sf_street_plaster")
    box(world, "sf_storefront_street_coping", (1.65, far_y, 2.24), (5.68, .16, .045), "sf_sill")
    for i, x in enumerate((-2.67, -.91, .85, 2.61, 4.37, 6.13)):
        box(world, f"sf_storefront_street_window_frame_{i}", (x, far_y + .13, 1.35),
            (.55, .014, .56), "sf_frame")
        for pane, offset in enumerate((-.268, .268)):
            box(world, f"sf_storefront_street_window_{i}_{pane}", (x + offset, far_y + .15, 1.35),
                (.247, .008, .509), "sf_street_glass")
    # The backdrop stops below the incoming rays, so the directional key reaches the glazing.
    box(world, "sf_storefront_sky", (1.6, -14.10, 2.02), (10.3, .012, 2.05), "sf_exterior_sky")


def room(world):
    """10 x 8 m shop with ceiling-mounted linear luminaires."""
    box(world, "sf_floor", (2.0, 0, -.004), (5.0, 4.0, .005), "sf_floor", group=2)
    for name, pos, half in (("sf_wall_back", (-1.0, 0, 1.4), (.05, 4.0, 1.4)), ("sf_wall_front", (7.0, 0, 1.4), (.05, 4.0, 1.4)),
                            ("sf_wall_left", (2.0, 4.0, 1.4), (5.0, .05, 1.4))):
        box(world, name, pos, half, "sf_wall")
    storefront(world)
    box(world, "sf_ceiling", (2.0, 0, 2.85), (5.0, 4.0, .03), "sf_ceiling")
    # Brand band above the back counter (green / blue stripes, fictional chain colours).
    box(world, "sf_band_green", (-.945, 0, 2.30), (.004, 4.0, .05), "sf_brand_green")
    box(world, "sf_band_blue", (-.945, 0, 2.20), (.004, 4.0, .05), "sf_brand_blue")
    for i, x in enumerate(TROFFER_COLUMNS):
        for j, y in enumerate(TROFFER_ROWS):
            box(world, f"sf_troffer_housing_{i}_{j}", (x, y, 2.817), (.71, .069, .009), "sf_rack")
            box(world, f"sf_troffer_strip_{i}_{j}", (x, y, 2.804), (.68, .047, .007), "sf_troffer_diffuser")


def counter_wood(assets):
    """Bake a satin walnut laminate with long, subtly wandering veneer fibres."""
    from PIL import Image

    rng = np.random.default_rng(740)
    u = np.linspace(0, 1, 1024)[None, :]
    v = np.linspace(0, 1, 512)[:, None]
    grain = v + .007 * np.sin(8 * u + 15 * v) + .002 * np.sin(21 * u - 19 * v)
    tone = np.zeros_like(grain)
    for frequency, strength in ((16, 3), (57, 5), (186, 5), (432, 2)):
        tone += strength * np.interp(grain, np.linspace(0, 1, frequency), rng.normal(0, 1, frequency))
    tone += rng.normal(0, .8, tone.shape)
    rgb = np.array([136, 100, 73]) + tone[..., None] * np.array([1, .77, .56])
    file = "counter_wood.png"
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(HERE / file, optimize=True)
    ET.SubElement(assets, "texture", name="sf_counter_wood", type="2d", file=file, colorspace="sRGB")
    ET.SubElement(assets, "material", name="sf_counter_wood", texture="sf_counter_wood", roughness=".64")


def counter_panel(world, assets, name, pos, width, height, *, mirror=False, quat=None):
    """A veneer strip with UVs along its long horizontal axis and 0.6 mm surface relief."""
    corners = ((width, -height), (-width, -height), (-width, height), (width, height))
    verts = [(dx, y, z) for dx in (-.0005, .0006) for y, z in corners]
    uv = (1, 1, 0, 1, 0, 0, 1, 0) if mirror else (0, 1, 1, 1, 1, 0, 0, 0)
    ET.SubElement(assets, "mesh", name=name, vertex=numbers(np.ravel(verts)),
                  face="0 1 2 0 2 3 4 7 6 4 6 5 0 4 5 0 5 1 1 5 6 1 6 2 2 6 7 2 7 3 3 7 4 3 4 0",
                  texcoord=numbers(uv * 2))
    geom = ET.SubElement(world, "geom", name=name, type="mesh", mesh=name, material="sf_counter_wood",
                         pos=numbers(pos), contype="0", conaffinity="0")
    if quat is not None:
        geom.set("quat", numbers(quat))


def counter(world, assets):
    x0, x1 = COUNTER_X
    y0, y1 = COUNTER_Y
    xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    body_h = TOP - .03
    counter_wood(assets)
    for name, color in (("sf_counter_wrap", ".42 .36 .30"), ("sf_counter_recess", ".46 .45 .42"),
                        ("sf_counter_rail", ".73 .71 .66")):
        ET.SubElement(assets, "material", name=name, rgba=f"{color} 1", roughness=".72")

    # Keep the working counter's two contact boxes. Cladding is submillimetre at its surfaces.
    box(world, "sf_counter_body", (xc, yc, body_h / 2), (hx, hy, body_h / 2), "sf_counter_body", collision=True)
    box(world, "sf_counter_top", (xc - .03, yc, TOP - .015), (hx + .05, hy + .02, .015), "sf_counter_top", collision=True)

    def fascia(prefix, lo, hi, count):
        y = (lo + hi) / 2
        half = (hi - lo) / 2
        wood_height = body_h - .10
        box(world, f"{prefix}_front_backing", (x1, y, .10 + wood_height / 2),
            (.00025, half, wood_height / 2), "sf_counter_wrap")
        box(world, f"{prefix}_kick", (x1, y, .05), (.00055, half, .05), "sf_kick")
        panel = (hi - lo) / count
        for i in range(count):
            counter_panel(world, assets, f"{prefix}_front_{i}", (x1, lo + (i + .5) * panel, .10 + wood_height / 2),
                          panel / 2 - .002, wood_height / 2 - .006, mirror=i % 2 == 1)

    def slab_edge(prefix, box_y, box_half_y):
        for side in (-1, 1):
            x = xc - .03 + side * (hx + .05)
            box(world, f"{prefix}_{side + 1}", (x, box_y, TOP - .021),
                (.00055, box_half_y, .007), "sf_counter_rail")

    fascia("sf_counter_body", y0, y1, 5)
    slab_edge("sf_counter_top_edge", yc, hy + .02)
    # Light laminate and tray fronts give the undershelf bays tonal detail on the existing solid face.
    for i, y in enumerate(np.linspace(y0 + .31, y1 - .31, 4)):
        box(world, f"sf_counter_body_inside_{i}", (x0, y, .44), (.00030, .23, .27), "sf_counter_recess")
        for j, z in enumerate((.19, .43, .68)):
            box(world, f"sf_counter_body_inside_{i}_rail_{j}", (x0 - .0003, y, z),
                (.0003, .225, .013), "sf_counter_rail")

    # End modules lengthen the run away from both reference arms. Their inner slabs meet the worktop overhang.
    for side, lo, hi in ((-1, y0 - .92, y0), (1, y1, y1 + 1.00)):
        prefix = f"sf_counter_extension_{side + 1}"
        dy = (hi - lo) / 2
        cy = (hi + lo) / 2
        end = lo if side < 0 else hi
        slab_cy = cy + side * .02
        box(world, f"{prefix}_body", (xc, cy, body_h / 2), (hx, dy, body_h / 2), "sf_counter_body")
        box(world, f"{prefix}_top", (xc - .03, slab_cy, TOP - .015), (hx + .05, dy, .015), "sf_counter_top")
        fascia(prefix, lo, hi, 2)
        slab_edge(f"{prefix}_top_edge", slab_cy, dy)
        q = (np.sqrt(.5), 0, 0, side * np.sqrt(.5))
        counter_panel(world, assets, f"{prefix}_end", (xc, end, .10 + (body_h - .10) / 2),
                      hx - .005, (body_h - .10) / 2 - .006, quat=q)
        box(world, f"{prefix}_end_kick", (xc, end, .05), (hx, .00055, .05), "sf_kick")
        box(world, f"{prefix}_end_wrap", (xc - .03, end + side * .02, TOP - .021),
            (hx + .05, .00055, .007), "sf_counter_rail")


def pos_terminal(world, assets):
    """Register (POS_XY): base unit, clerk screen (tilted to the clerk), customer screen (to the customer),
    card reader, receipt printer, handheld scanner."""
    x, y = POS_XY
    box(world, "sf_pos_base", (x, y, TOP + .05), (.20, .22, .05), "sf_pos_light", collision=True)
    box(world, "sf_pos_base_drawer_face", (x - .20, y, TOP + .044), (.0004, .18, .033), "sf_pos")
    for i, dy in enumerate((-.088, .088)):
        box(world, f"sf_pos_base_drawer_slot_{i}", (x - .2004, y + dy, TOP + .053),
            (.0002, .063, .007), "sf_cabinet")
    # Clerk screen on a stem, facing -X.
    box(world, "sf_pos_stem", (x - .05, y, TOP + .16), (.02, .03, .06), "sf_pos")
    q = (np.cos(np.radians(-10)/2), 0, np.sin(np.radians(-10)/2), 0)
    box(world, "sf_pos_screen", (x - .07, y, TOP + .32), (.015, .11, .17), "sf_pos", quat=q)
    label_png(HERE / "pos_screen.png", "合计 ¥ 28.60", "商品 3 件 · 会员积分 +28", bg="#e8f1f6", ink="#16324a", size=(300, 460))
    sign(world, assets, "sf_pos_ui", (x - .0865, y, TOP + .32), (.20, .31), "pos_screen.png", quat=q)
    # Customer screen facing +X.
    box(world, "sf_pos_cust", (x + .12, y, TOP + .30), (.012, .10, .14), "sf_pos")
    box(world, "sf_pos_cust_stem", (x + .12, y, TOP + .135), (.018, .028, .039), "sf_pos")
    box(world, "sf_pos_cust_ui", (x + .132, y, TOP + .30), (.0015, .090, .128), "sf_pos_ui")
    box(world, "sf_card_reader", (x + .16, y - .17, TOP + .06), (.03, .045, .06), "sf_pos")
    box(world, "sf_pos_reader_case", (x + .16, y - .17, TOP + .128), (.036, .044, .028), "sf_pos")
    ET.SubElement(assets, "material", name="sf_pos_reader_lcd", rgba=".24 .37 .42 1", roughness=".42")
    box(world, "sf_pos_reader_screen", (x + .173, y - .17, TOP + .156), (.013, .032, .0012), "sf_pos_reader_lcd")
    for i, dx in enumerate((-.023, -.013, -.003)):
        for j, dy in enumerate((-.022, 0, .022)):
            material = "sf_brand_green" if (i, j) == (0, 2) else "sf_pos_light"
            box(world, f"sf_pos_reader_key_{i}_{j}", (x + .16 + dx, y - .17 + dy, TOP + .157),
                (.0038, .007, .0018), material)
    box(world, "sf_printer", (x - .02, y + .17, TOP + .045), (.07, .06, .045), "sf_pos_light")
    box(world, "sf_pos_printer_cover", (x - .02, y + .17, TOP + .121), (.066, .058, .021), "sf_pos_light")
    box(world, "sf_pos_printer_slot", (x - .034, y + .17, TOP + .142), (.008, .044, .0014), "sf_pos")
    box(world, "sf_pos_printer_paper", (x - .037, y + .17, TOP + .151), (.022, .038, .0005), "sf_wall", quat=q)

    # The charging cradle and tilted trigger-grip barcode scanner sit on the far end of the POS.
    sx, sy = x + .135, y + .169
    ET.SubElement(assets, "material", name="sf_pos_scanner_glass", rgba=".25 .09 .10 1", roughness=".34")
    box(world, "sf_pos_scanner_cradle", (sx, sy, TOP + .111), (.045, .038, .011), "sf_pos")
    box(world, "sf_pos_scanner_contact", (sx + .005, sy, TOP + .125), (.029, .027, .010), "sf_pos_light")
    grip_tilt = (np.cos(np.radians(12)), 0, -np.sin(np.radians(12)), 0)
    box(world, "sf_pos_scanner_grip", (sx + .003, sy, TOP + .161), (.017, .017, .040), "sf_pos_light", quat=grip_tilt)
    box(world, "sf_pos_scanner_trigger", (sx - .019, sy, TOP + .171), (.008, .012, .014), "sf_pos", quat=grip_tilt)
    box(world, "sf_pos_scanner_head", (sx - .025, sy, TOP + .208), (.038, .035, .024), "sf_pos_light")
    box(world, "sf_pos_scanner_bezel", (sx - .064, sy, TOP + .208), (.004, .032, .019), "sf_pos")
    box(world, "sf_pos_scanner_window", (sx - .069, sy, TOP + .208), (.0015, .026, .013), "sf_pos_scanner_glass")
    box(world, "sf_pos_scanner_led", (sx - .002, sy, TOP + .232), (.010, .006, .0013), "sf_brand_green")


def hot_tray_finish(assets):
    from PIL import Image, ImageDraw

    # Opaque underlay preserves the actual solid support surface. Highlights and shadows
    # printed into the finish give the rods their round profile without visible through-holes.
    width, height = 576, 416
    image = Image.new("RGB", (width, height), "#555754")
    draw = ImageDraw.Draw(image)
    for v in range(12, height - 10, 26):
        draw.line((10, v + 2, width - 10, v + 2), fill="#373a38", width=7)
        draw.line((10, v, width - 10, v), fill="#9b9f98", width=5)
        draw.line((10, v - 1, width - 10, v - 1), fill="#bfc0b5")
    for u in range(15, width - 10, 15):
        draw.line((u + 2, 7, u + 2, height - 8), fill="#414441", width=5)
        draw.line((u, 7, u, height - 8), fill="#adafa8", width=4)
        draw.line((u - 1, 7, u - 1, height - 8), fill="#d4d3c7")
    draw.rounded_rectangle((4, 4, width - 5, height - 5), radius=11, outline="#b7b9b1", width=6)
    draw.rounded_rectangle((9, 9, width - 10, height - 10), radius=7, outline="#777e78", width=2)
    image.save(HERE / "hot_wire_grid.png", optimize=True)
    ET.SubElement(assets, "texture", name="sf_hot_wire", type="2d", file="hot_wire_grid.png")
    ET.SubElement(assets, "material", name="sf_hot_wire", texture="sf_hot_wire", roughness=".78", metallic=".16")


def hot_glass(world, assets, x, y, z, half_width):
    """Thin curved glazing between the two original side panels on the customer side."""
    section = ((.192, .041), (.197, .121), (.199, .208), (.197, .300),
               (.190, .375), (.177, .430), (.160, .479))
    vertices = [(x + dx + s, y + dy, z + dz) for dx, dz in section
                for s, dy in ((.001, -half_width), (.001, half_width), (-.001, half_width), (-.001, -half_width))]
    quads = [(0, 1, 2, 3)]
    for row in range(len(section) - 1):
        start = row * 4
        for k in range(4):
            a, b = start + k, start + (k + 1) % 4
            quads.append((a, a + 4, b + 4, b))
    end = (len(section) - 1) * 4
    quads.append((end + 3, end + 2, end + 1, end))
    faces = [str(index) for a, b, c, d in quads for index in (a, c, b, a, d, c)]
    ET.SubElement(assets, "mesh", name="sf_hot_curve", vertex=numbers(v for point in vertices for v in point),
                  face=" ".join(faces), smoothnormal="true")
    ET.SubElement(world, "geom", name="sf_hot_curve", type="mesh", mesh="sf_hot_curve",
                  material="sf_hot_glass_mat", contype="0", conaffinity="0")
    for index, (dx, dz) in enumerate((section[0], section[-1])):
        box(world, f"sf_hot_gasket_{index}", (x + dx, y, z + dz), (.004, half_width, .004), "sf_hot_gasket")
    for index, ((x0, z0), (x1, z1)) in enumerate(zip(section, section[1:])):
        angle = np.arctan2(x1 - x0, z1 - z0) / 2
        half = np.hypot(x1 - x0, z1 - z0) / 2
        for edge, dy in enumerate((-half_width, half_width)):
            box(world, f"sf_hot_gasket_edge_{edge}_{index}", (x + (x0 + x1) / 2, y + dy, z + (z0 + z1) / 2),
                (.003, .003, half + .0005), "sf_hot_gasket", quat=(np.cos(angle), 0, np.sin(angle), 0))


def hot_case(world, assets):
    """Two original support tiers and an open clerk side, with curved customer glazing."""
    x, y = HOT_CASE
    w, d, h = .56, .40, .52
    base = TOP
    box(world, "sf_hot_base", (x, y, base + .02), (d / 2, w / 2, .02), "sf_steel", collision=True)
    box(world, "sf_hot_roof", (x, y, base + h - .02), (d / 2, w / 2, .02), "sf_steel", collision=True)
    for s in (-1, 1):
        box(world, f"sf_hot_side_{int(s > 0)}", (x, y + s * (w / 2 - .01), base + h / 2), (d / 2, .01, h / 2), "sf_steel", collision=True)
    hot_glass(world, assets, x, y, base, w / 2 - .01)
    box(world, "sf_hot_lamp", (x, y, base + h - .045), (d / 2 - .03, w / 2 - .03, .004), "sf_warm_light")
    # Upper tier 0.26 m up: a level hand holding a 0.12 m sleeve 8 cm above its base has its palm housing
    # 6.6 cm above the TCP.
    hot_tray_finish(assets)
    for i, z in enumerate((.04, .26)):
        box(world, f"sf_hot_tier_{i}", (x, y, base + z), (d / 2 - .01, w / 2 - .02, .005), "sf_hot_wire", collision=True)
    angle = np.radians(15) / 2
    tilt = (np.cos(angle), 0, -np.sin(angle), 0)
    for i, (y_offset, flavour, ink, paper) in enumerate(((-.109, "原味", "#244335", "#eff5d9"),
                                                        (.109, "香辣", "#9a3523", "#fff0d9"))):
        name = f"hot_price_{i}"
        label_png(HERE / f"{name}.png", flavour, "炸物  ¥ 9.80", bg=paper, ink=ink)
        sign(world, assets, f"sf_{name}", (x + .204, y + y_offset, base + .082), (.202, .032), f"{name}.png", quat=tilt)
    box(world, "sf_hot_rail_upper", (x + .202, y, base + .258), (.004, .252, .009), "sf_steel", quat=tilt)
    label_png(HERE / "hot_promo.png", "热食现做", "WARM FROM THE COUNTER", bg="#fbe7b5", ink="#a23924", size=(540, 108))
    sign(world, assets, "sf_hot_promo", (x + .205, y, base + .020), (.480, .031), "hot_promo.png")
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


def shelf_atlas(assets, name, count, columns, size, paint):
    """Shared printed packaging or shelf-card texture, with a gutter around each UV tile."""
    from PIL import Image, ImageDraw

    width, height = size
    atlas = Image.new("RGB", (columns * width, ((count + columns - 1) // columns) * height), "#222625")
    tiles = []
    for i in range(count):
        x, y = i % columns * width, i // columns * height
        cell = Image.new("RGB", size)
        paint(ImageDraw.Draw(cell), i, width, height)
        atlas.paste(cell, (x, y))
        tiles.append(((x + 2) / atlas.width, 1 - (y + height - 2) / atlas.height,
                      (x + width - 2) / atlas.width, 1 - (y + 2) / atlas.height))
    atlas.save(HERE / f"{name}.png", optimize=True)
    ET.SubElement(assets, "texture", name=name, type="2d", file=f"{name}.png")
    ET.SubElement(assets, "material", name=name, texture=name, rgba="1 1 1 1",
                  roughness=".80", specular=".12", shininess=".10")
    return tiles


def stock_art(assets):
    from os import environ
    from PIL import ImageFont

    path = environ.get("RRL_FONT_BOLD", "C:/Windows/Fonts/msyhbd.ttc")
    small, large, price = (ImageFont.truetype(path, size) for size in (11, 25, 16))
    products = (
        ("TOVEL", "LEMON", "#227286", "#b6d7d4", "#f0c95c"),
        ("Molchi", "COCOA", "#512f2e", "#f5d2aa", "#d28b53"),
        ("KIVUO", "MINT", "#2f6751", "#cbe1b7", "#85ad71"),
        ("Pippa & Co", "PEACH", "#813a4d", "#f7c5b3", "#e57758"),
        ("SELOFT", "SEA SALT", "#274d85", "#cfdeed", "#7aa2d8"),
        ("BUNTRI", "SESAME", "#8d491a", "#f2d696", "#ce8a32"),
        ("Nabiko", "PLUM", "#604078", "#e1c7e3", "#aa72b1"),
        ("RINOMA", "GREEN TEA", "#465b33", "#e1e8bc", "#8ba650"),
    )

    def package(d, i, w, h):
        brand, flavour, dark, light, accent = products[i % len(products)]
        style = i // len(products)
        d.rectangle((0, 0, w, h), fill=dark)
        if style == 2:
            # The printed band is centred on the shopper-facing side of the unrolled cylinder.
            for x in (14, w - 17):
                d.rectangle((x, 0, x + 3, h), fill=accent)
            d.rectangle((0, 0, w, 17), fill="#aab5b7")
            d.rectangle((0, h - 17, w, h), fill="#c4cbca")
        elif style == 1:
            d.rectangle((0, 0, w, h), fill=light)
            d.polygon(((0, h * .42), (w, h * .31), (w, h), (0, h)), fill=dark)
            for y in (5, 11, h - 11, h - 5):
                d.line((0, y, w, y), fill=accent, width=2)
        else:
            d.polygon(((0, 0), (w, 0), (w, h * .57), (0, h * .77)), fill=light)
            d.line((0, h * .77, w, h * .57), fill=accent, width=4)
        d.text((w / 2, h * .28), brand, font=large, fill=light if style == 2 else dark, anchor="mm")
        for dx, dy, radius in ((0, 0, 17), (18, -8, 12), (-18, 6, 10)):
            x, y = w / 2 + dx, h * .57 + dy
            d.ellipse((x - radius, y - radius, x + radius, y + radius), fill=accent, outline=light, width=2)
            d.arc((x - radius + 3, y - radius + 3, x + radius - 3, y + radius - 3), 200, 305, fill=light, width=2)
        if style == 2:
            d.text((w / 2, h * .78), "SPARKLING " + flavour, font=small, fill=light, anchor="mm")
        else:
            d.text((w / 2, h * .80), flavour, font=small, fill=light, anchor="mm")
            d.text((w / 2, h * .90), "60 g" if style == 0 else "120 g", font=small, fill=light, anchor="mm")

    def card(d, i, w, h):
        d.rectangle((0, 0, w, h), fill="#303535")
        d.rectangle((1, 1, w - 1, 14), fill="#ecece2")
        d.text((5, 7), f"{220 + i % 7 * 10}", font=small, fill="#222625", anchor="lm")
        for x in (33, 36, 38, 42, 45, 47):
            d.line((x, 4, x, 12), fill="#404340")
        d.text((w / 2, 25), f"{41 + i:03d}", font=price, fill="#ffffff", anchor="mm")

    labels = shelf_atlas(assets, "sf_stock_labels", 24, 6, (216, 156), package)
    cards = shelf_atlas(assets, "sf_stock_cards", 150, 15, (52, 36), card)
    return labels, cards


def stock_mesh(world, assets, name, mesh, material):
    # Mesh uses independent face corners. Share repeated XYZ and UV values in the exchanged OBJ.
    vertices = [numbers(point) for point in mesh.vertices]
    uvs = [numbers(uv) for uv in mesh.uvs]
    vertex_ids = {value: i for i, value in enumerate(dict.fromkeys(vertices), 1)}
    uv_ids = {value: i for i, value in enumerate(dict.fromkeys(uvs), 1)}
    corner = [f"{vertex_ids[point]}/{uv_ids[uv]}" for point, uv in zip(vertices, uvs)]
    with (HERE / f"{name}.obj").open("w", encoding="ascii", newline="\n") as file:
        file.writelines(f"v {point}\n" for point in vertex_ids)
        file.writelines(f"vt {uv}\n" for uv in uv_ids)
        for face in mesh.faces:
            if len({vertices[i - 1] for i in face}) == 3:
                file.write("f " + " ".join(corner[i - 1] for i in face) + "\n")
    ET.SubElement(assets, "mesh", name=name, file=f"{name}.obj")
    ET.SubElement(world, "geom", name=name, type="mesh", mesh=name, material=material, contype="0", conaffinity="0")


def stock_box(mesh, centre, size, tile, face):
    u0, v0, u1, v1 = tile
    faces = [[(u0 + .015 * (u1 - u0), v0 + .03 * (v1 - v0))] * 4 for _ in range(6)]
    faces[face] = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
    mesh.box(centre, size, face_uv=faces)


def stock_packet(mesh, x, y, z, width, height, tile, face):
    """Food pouch with crimped ends, a filled body, and a continuous printed face."""
    u0, v0, u1, v1 = tile
    profile = ((0, .011, .93), (.08, .037, 1), (.24, .064, 1), (.80, .056, 1), (1, .011, .95))
    rings = [((x - d / 2, y + width * w / 2, z + height * t), (x - d / 2, y - width * w / 2, z + height * t),
              (x + d / 2, y - width * w / 2, z + height * t), (x + d / 2, y + width * w / 2, z + height * t))
             for t, d, w in profile]
    flat_uv = [(u0 + .015 * (u1 - u0), v0 + .03 * (v1 - v0))] * 4
    for step, (lower, upper) in enumerate(zip(rings, rings[1:])):
        va = v0 + (v1 - v0) * profile[step][0]
        vb = v0 + (v1 - v0) * profile[step + 1][0]
        for i in range(4):
            j = (i + 1) % 4
            uv = ((u0, va), (u1, va), (u1, vb), (u0, vb)) if i == face else flat_uv
            mesh.quad((lower[i], lower[j], upper[j], upper[i]), uv)
    mesh.quad(rings[0][::-1], flat_uv)
    mesh.quad(rings[-1], flat_uv)


def back_wall(world, assets, labels, cards):
    """Six numbered shelf rows of fictional packaged goods behind the cashier."""
    stock, numbers_mesh = Mesh(), Mesh()
    for i, y in enumerate(np.linspace(-1.4, 1.4, 5)):
        box(world, f"sf_back_cab_{i}", (-.865, y, 1.65), (.035, .285, .50), "sf_cabinet")
        for side in (-1, 1):
            box(world, f"sf_back_upright_{i}_{side}", (-.748, y + side * .276, 1.65),
                (.107, .009, .50), "sf_cabinet")
        for r in range(6):
            z = 1.17 + r * .157
            box(world, f"sf_back_shelf_{i}_{r}", (-.748, y, z), (.107, .27, .008), "sf_cabinet")
            for c in range(5):
                col = y - .216 + c * .108
                tile = labels[(i * 2 + (r // 2) * 3 + c // 2 + r % 2) % 8]
                if (i * 7 + r * 5 + c) % 19:
                    height = .095 + .008 * ((i + r + c * 2) % 4)
                    stock_box(stock, (-.704 - .006 * (c % 2), col, z + .008 + height / 2),
                              (.104, .083 + .008 * (c % 2), height), tile, 1)
                stock_box(numbers_mesh, (-.638, col, z + .007), (.007, .099, .035), cards[r * 25 + i * 5 + c], 1)
    stock_mesh(world, assets, "sf_stock_back", stock, "sf_stock_labels")
    stock_mesh(world, assets, "sf_stock_numbers", numbers_mesh, "sf_stock_cards")
    box(world, "sf_back_counter", (-.70, 0, .45), (.20, 1.6, .45), "sf_counter_body")
    for k, z in enumerate((1.06, 1.36)):
        box(world, f"sf_microwave_{k}", (-.66, -1.0, z), (.20, .24, .14), "sf_pos_light")
        box(world, f"sf_microwave_door_{k}", (-.455, -1.03, z), (.004, .17, .11), "sf_pos")


def sales_floor(world, assets, labels, cards):
    """Open gondola shelves with carton/pouch mixes and a stocked cold-drink wall."""
    stock, prices = Mesh(), Mesh()
    for g, y in enumerate((-1.8, .0, 1.8)):
        x = 3.2
        box(world, f"sf_gondola_{g}", (x, y, .68), (.025, .55, .68), "sf_rack")
        box(world, f"sf_gondola_plinth_{g}", (x, y, .07), (.29, .54, .07), "sf_cabinet")
        box(world, f"sf_gondola_cap_{g}", (x, y, 1.37), (.042, .55, .025), "sf_rack")
        for r in range(4):
            z = .153 + r * .325
            box(world, f"sf_gondola_shelf_{g}_{r}", (x, y, z), (.30, .55, .014), "sf_rack")
            for side in (-1, 1):
                face = 0 if side < 0 else 1
                edge = x + side * .30
                box(world, f"sf_gondola_rail_{g}_{r}_{side}", (edge, y, z), (.007, .55, .016), "sf_pos_light")
                for c in range(6):
                    variant = (g * 3 + r * 2 + c // 2 + side) % 8
                    col = y - .45 + c * .18
                    height = .154 + .016 * ((r * 3 + c) % 6)
                    front = x + side * (.215 + .012 * ((g + r + c) % 4))
                    if (g + r + c) % 3:
                        stock_packet(stock, front, col, z + .014, .126, height, labels[8 + variant], face * 2)
                    else:
                        stock_box(stock, (front, col, z + .014 + height / 2), (.082, .114, height), labels[variant], face)
                    stock_box(prices, (edge + side * .007, col, z), (.001, .057, .024), cards[variant], face)
    stock_mesh(world, assets, "sf_stock_gondolas", stock, "sf_stock_labels")
    stock_mesh(world, assets, "sf_stock_gondola_prices", prices, "sf_stock_cards")
    cold_wall(world, assets, labels)


def cold_wall(world, assets, labels):
    ET.SubElement(assets, "material", name="sf_cold_pane", rgba=".77 .89 .95 .10", roughness=".42")
    ET.SubElement(assets, "material", name="sf_cold_aluminium", rgba=".64 .67 .68 1", metallic=".2", roughness=".48")
    box(world, "sf_cold_back", (5.63, -.01, 1.0), (.022, 2.96, 1.0), "sf_pos_light")
    box(world, "sf_cold_plinth", (5.48, -.01, .06), (.15, 2.96, .06), "sf_cabinet")
    box(world, "sf_cold_canopy", (5.48, -.01, 1.97), (.15, 2.96, .046), "sf_cold_aluminium")
    for r in range(7):
        box(world, f"sf_cold_shelf_{r}", (5.50, -.01, .145 + r * .253), (.142, 2.94, .008), "sf_pos_light")
    stock = Mesh()
    for k in range(8):
        y = -2.6 + k * .74
        for side in (-1, 1):
            box(world, f"sf_cold_stile_{k}_{side}", (5.337, y + side * .352, 1.04),
                (.021, .018, .92), "sf_cold_aluminium")
        for z in (.135, 1.925):
            box(world, f"sf_cold_rail_{k}_{z}", (5.337, y, z), (.021, .335, .017), "sf_cold_aluminium")
        box(world, f"sf_cold_glass_{k}", (5.343, y, 1.03), (.002, .336, .879), "sf_cold_pane")
        box(world, f"sf_cold_led_{k}", (5.372, y + .326, 1.03), (.004, .007, .875), "sf_cold_diffuser")
        hy = y - .324
        for j, z in enumerate((.85, 1.15)):
            box(world, f"sf_cold_mount_{k}_{j}", (5.311, hy, z), (.025, .014, .012), "sf_cabinet")
        ET.SubElement(world, "geom", name=f"sf_cold_handle_{k}", type="capsule", pos=numbers((5.282, hy, 1.0)),
                      size=".012 .15", material="sf_cabinet", contype="0", conaffinity="0")
        for r in range(7):
            for c in range(8):
                if (k * 3 + r * 5 + c) % 31 == 0:
                    continue
                u0, v0, u1, v1 = labels[16 + (k * 3 + r * 2 + c // 2) % 8]
                yb = y - .275 + c * .0785
                z = .153 + r * .253
                height = (.196, .164, .211, .147)[(k + r * 3 + c // 2) % 4]
                radius = .028 + .0015 * ((r + c) % 3)
                if height > .17:
                    profile = [(radius, z), (radius, z + height * .74),
                               (.52 * radius, z + height * .88), (.52 * radius, z + height)]
                else:
                    profile = [(.92 * radius, z), (radius, z + .006),
                               (radius, z + height - .006), (.92 * radius, z + height)]
                bottle = Mesh()
                bottle.lathe([(0, z), *profile, (0, z + height)], n=8, u_range=(u0, u1), v_range=(v0, v1))
                # The +X label seam faces the rear. Vary the setback to reveal the shelf in the gaps.
                offset = len(stock.vertices)
                stock.vertices.extend((x + 5.414 + .014 * ((k + c) % 3), dy + yb, ez) for x, dy, ez in bottle.vertices)
                stock.uvs.extend(bottle.uvs)
                stock.faces.extend(tuple(index + offset for index in face) for face in bottle.faces)
    stock_mesh(world, assets, "sf_stock_drinks", stock, "sf_stock_labels")


def lights(world):
    ET.SubElement(world, "light", name="window_daylight", type="directional", dir="-.14 .96 -.48",
                  diffuse=".91 .92 .89", intensity="31200", bulbradius=".34", castshadow="true")
    # Linear RGB approximates a 4000 K diffuser. Daylight keeps the aisles closer to neutral.
    for i, x in enumerate(TROFFER_COLUMNS):
        for j, y in enumerate(TROFFER_ROWS):
            shadow = (i, j) in ((0, 1), (2, 2))
            ET.SubElement(world, "light", name=f"troffer_{i}_{j}", pos=numbers((x, y, 2.77)),
                          dir="0 0 -1", type="spot", diffuse=".66 .51 .36", specular=".025 .025 .025",
                          intensity="220000" if i == 0 else "157000", cutoff="77", softness=".63",
                          bulbradius=".46", castshadow=str(shadow).lower())
    for i, x in enumerate((1.05, 3.95)):
        ET.SubElement(world, "light", name=f"gi_window_{i}", pos=numbers((x, -3.76, 1.83)),
                      dir="-.15 1 -.42", type="spot", diffuse=".54 .52 .46", specular="0 0 0",
                      intensity="104000", cutoff="76", softness=".72", castshadow="false")
    # Low-contrast skylight over the exterior pavement and pedestrian setback.
    for i, x in enumerate((.65, 4.10)):
        ET.SubElement(world, "light", name=f"exterior_sky_fill_{i}", pos=numbers((x, -8.20, 5.1)),
                      dir="0 -.42 -1", type="spot", diffuse=".62 .72 .82", specular="0 0 0",
                      intensity="540000", cutoff="59", softness=".60", castshadow="false")
    # The visible side of the opposite building is in shade and receives diffuse skylight.
    for i, x in enumerate((-2.7, 1.15, 5.0)):
        ET.SubElement(world, "light", name=f"facade_skylight_{i}", pos=numbers((x, -11.2, 2.68)),
                      type="point", diffuse=".73 .81 .88", intensity="125000", castshadow="false")
    for i, x in enumerate((.12, 2.16, 4.66)):
        for j, y in enumerate((-1.7, 1.7)):
            ET.SubElement(world, "light", name=f"gi_ceiling_{i}_{j}", pos=numbers((x, y, .85)),
                          dir="0 0 1", type="spot", diffuse=".38 .36 .34", specular="0 0 0",
                          intensity="154000", cutoff="88", softness=".68", castshadow="false")
    for i, y in enumerate((-1.90, -.59, .72, 2.03)):
        ET.SubElement(world, "light", name=f"gi_stock_wall_{i}", pos=numbers((.55, y, 2.56)),
                      dir="-1 0 -.49", type="spot", diffuse=".44 .39 .34", specular="0 0 0",
                      intensity="57000", cutoff="73", softness=".72", castshadow="false")
    for i, y in enumerate((-.72, .76)):
        ET.SubElement(world, "light", name=f"gi_counter_{i}", pos=numbers((-.13, y, .54)), dir="1 0 -.12", type="spot",
                      diffuse=".53 .49 .42", specular="0 0 0", intensity="36000", cutoff="86", exponent="1", castshadow="false")
    for i, y in enumerate((-.81, .91)):
        ET.SubElement(world, "light", name=f"gi_counter_front_{i}", pos=numbers((2.01, y, 1.28)), dir="-1 0 -.40", type="spot",
                      diffuse=".43 .39 .34", specular="0 0 0", intensity="47000", cutoff="78", exponent="1", castshadow="false")
    for i, y in enumerate((-2.23, -.75, .73, 2.21)):
        for j, z in enumerate((.93, 1.71)):
            ET.SubElement(world, "light", name=f"cold_stock_{i}_{j}", pos=numbers((5.365, y, z)),
                          dir="1 0 -.80", type="spot", diffuse=".47 .63 .84", specular="0 0 0",
                          intensity="2800", cutoff="73", softness=".61", castshadow="false")
        ET.SubElement(world, "light", name=f"gi_cold_aisle_{i}", pos=numbers((4.54, y, 1.38)),
                      dir="1 0 -.27", type="spot", diffuse=".42 .52 .64", specular="0 0 0",
                      intensity="17400", cutoff="70", softness=".71", castshadow="false")
    # Warm light inside the hot case.
    x, y = HOT_CASE
    ET.SubElement(world, "light", name="hot_case_lamp", pos=numbers((x, y, TOP + .46)), dir="0 0 -1", type="spot",
                  diffuse=".9 .72 .49", specular="0 0 0", intensity="9600", cutoff="75", exponent="1", castshadow="false")
    ET.SubElement(world, "light", name="gi_hot_opening", pos=numbers((x - .36, y, TOP + .31)), dir="1 0 -.55", type="spot",
                  diffuse=".65 .59 .52", specular="0 0 0", intensity="9600", cutoff="65", exponent="1", castshadow="false")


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
    # Keep the original clipping distances when the visual-only street expands the scene bounds.
    ET.SubElement(scene, "statistic", extent="18.38508545944616")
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
    labels, cards = stock_art(assets)
    back_wall(world, assets, labels, cards)
    sales_floor(world, assets, labels, cards)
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
    camera(world, "review_floor", (5.08, 3.03, 2.24), (1.5, -.5, .82), 66)
    camera(world, "review_top", (.45, .0, 2.6), (.65, .0, .5), 80)
    camera(world, "review_aisle", (1.75, 2.35, 1.88), (3.19, .02, .78), 65)
    camera(world, "review_cold", (4.20, 3.35, 1.70), (5.45, .35, 1.03), 66)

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
