"""Regenerate the frozen MJCF and scene configuration with python -m scenes.warehouse_v0.build.

Tote hand-off cell modelled on Agility Digit x GXO: an AMR parks in front of the robot with a tote
on its top deck; the robot lifts it with both hands, turns at the waist and sets it on the inlet of
the outbound roller conveyor on its right.
"""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml

from rrl.assets.library import AssetLibrary

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
AMR_X = .72                     # AMR centre; its top deck starts 0.35 m in front of the robot
DECK = .74                      # AMR top deck and conveyor roller tops share this height
# Tote centres on the deck. At x = 0.52 lifting the pinched tote 8 cm failed IK (warehouse_v2, amr_01);
# at x = 0.46 a 4-degree yaw left the front edge 0.5 mm from the deck edge (Codex review C1-04).
TOTE_SLOTS = [[x, y, DECK] for x in (.47, .485, .50) for y in (-.03, 0., .03)]
YAWS_DEG = (-4., 0., 4.)        # stratified: each state gets its own slot and a yaw at an edge or the middle
# The waist turns about an axis near (0.16, 0) (tools/waist_carry): a tote held 0.34 m in front of it
# swings to (0.168, -0.340) when the waist turns to -1.55 rad. The conveyor's centre line sits on that
# swing; its inlet legs stay 5 cm clear of the chassis wheels (tools reach / extents, 2026-11-24).
CONVEYOR_INLET = (.168, -.24)   # inlet end of the conveyor; it runs toward -Y
TOTE_ON_CONVEYOR = (.168, -.39) # where the reference sets the tote down (0.39 m in front of the waist axis)
# Variants for the harder tasks (each writes scenes/warehouse_v0/<variant>/; "base" is the L1 scene).
#   queue  (L2): a tote already waits on the conveyor; the new one goes into the free inlet before it.
#   crowded (L3): a tote stopped half-way into the inlet, overlapping the place where the new one goes;
#                push it down the line first, then set the new tote down. (A first L3, "tote at the far
#                end of the AMR, too far to lift", was dropped: with the 80-degree wrist the lift is
#                reachable there and the wrong solution "lift in place" succeeded -- warehouse v10 admit.)
#   branch (L4): a staging stand on the left (mirror of the conveyor); in half the initial states a tote
#                blocks the conveyor inlet and the new tote must be staged instead.
VARIANTS = ("base", "queue", "crowded", "branch")
QUEUE_Y = -.65                  # waiting tote centre on the conveyor (its near edge 6 cm past the new one)
CROWDED_Y = -.45                # the stopped tote: spans y -0.35..-0.55, overlapping the place (-0.29..-0.49)
DOWNSTREAM_Y = -.49             # after the push its near edge must be past here (a 15 cm command moved it
                                # 13.4-13.7 cm in v12; 16 cm from -0.45 leaves it at about -0.595, edge -0.495)
STAGE_XY = (.14, .40)           # staging stand centre; the reference stages the tote at (0.168, +0.39)
TOTE_ON_STAGE = (.168, .39)
STANDBY = {"left_arm_joint1": .8344, "left_arm_joint2": .845, "left_arm_joint3": -1.092, "left_arm_joint4": -2.2281,
           "left_arm_joint5": 2.2937, "left_arm_joint6": .7354, "left_arm_joint7": -1.3619,
           "right_arm_joint1": 2.3073, "right_arm_joint2": .8451, "right_arm_joint3": -2.0498, "right_arm_joint4": 2.2281,
           "right_arm_joint5": -2.2937, "right_arm_joint6": -.7354, "right_arm_joint7": 1.3617}
STATES = [f"amr_{i:02d}" for i in range(1, 11)]
# Branch variant: states k and k+5 share the AMR tote's pose and exactly one of each pair has the
# inlet blocked, so neither the pose nor the state number's parity tells blocked from free (Codex
# review C6-03: odd = blocked, and the pose identified the state).
BRANCH_PAIRS = [(STATES[k], STATES[k + 5]) for k in range(5)]
BLOCKED = ["amr_01", "amr_04", "amr_05", "amr_07", "amr_08"]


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


def finishes(asset, out):
    # MuJoCo reads PNG, not JPEG: convert the ambientCG originals (kept unchanged) into the scene folder.
    import os
    from PIL import Image, ImageDraw, ImageEnhance, ImageOps

    floor = REPO / "assets/third_party/ambientcg_concrete034"
    color = Image.open(floor / "color.jpg").convert("RGB")
    color = ImageEnhance.Contrast(color).enhance(1.28)
    color = Image.blend(color, Image.new("RGB", color.size, (163, 166, 162)), .22)
    roughness = Image.open(floor / "roughness.jpg").convert("RGB").point(lambda value: 155 + .26 * value)
    normal = Image.open(floor / "normalgl.jpg").convert("RGB")
    normal = Image.blend(normal, Image.new("RGB", normal.size, (128, 128, 255)), .58)
    for role, pixels in (("rgb", ImageEnhance.Color(color).enhance(.45)), ("roughness", roughness),
                         ("normal", normal)):
        target = HERE / f"floor_{role}.png"
        pixels.save(target, optimize=True)
        ET.SubElement(asset, "texture", name=f"wh_floor_{role}", type="2d",
                      file=Path(os.path.relpath(target, out)).as_posix())
    floor_mat = ET.SubElement(asset, "material", name="wh_floor", rgba=".95 .95 .93 1", roughness=".7",
                              texrepeat=".34 .34", texuniform="true")
    for role in ("rgb", "roughness", "normal"):
        ET.SubElement(floor_mat, "layer", role=role, texture=f"wh_floor_{role}")
    # Paper fibre and fine creases are visible on the cartons without assigning different box meshes.
    rng = np.random.default_rng(262)
    fibre = rng.normal(0, 3, (384, 384)) + rng.normal(0, 3, (384, 1))
    kraft = Image.fromarray(np.clip(232 + fibre, 0, 255).astype(np.uint8)).convert("RGB")
    target = HERE / "kraft_rgb.png"
    kraft.save(target, optimize=True)
    ET.SubElement(asset, "texture", name="wh_kraft", type="2d",
                  file=Path(os.path.relpath(target, out)).as_posix(), colorspace="sRGB")
    for name, rgb, rough, metal in (
        ("wh_wall", (.82, .82, .79), .86, 0), ("wh_wall_band", (.53, .55, .53), .8, 0),
        ("wh_ceiling", (.83, .85, .85), .79, 0), ("wh_column", (.60, .64, .65), .62, .13),
        ("wh_roof_rib", (.60, .64, .67), .66, .12),
        ("wh_safety", (.91, .66, .07), .78, 0), ("wh_paint", (.83, .84, .76), .85, 0),
        ("wh_walkway", (.21, .40, .29), .78, 0), ("wh_joint", (.34, .34, .32), .9, 0),
        ("wh_upright", (.15, .27, .43), .59, .19), ("wh_beam", (.82, .34, .10), .58, .1),
        ("wh_pallet", (.53, .40, .25), .9, 0), ("wh_carton", (.64, .49, .32), .88, 0),
        ("wh_carton_dark", (.54, .39, .23), .9, 0), ("wh_tape", (.76, .65, .46), .62, 0),
        ("wh_wrap", (.89, .92, .93, .13), .37, 0), ("wh_paper", (.90, .90, .84), .85, 0),
        ("wh_lamp", (1., .97, .90), .64, 0), ("wh_lamp_body", (.24, .27, .29), .62, .22),
        ("wh_guard", (.95, .68, .07), .57, .1), ("wh_red", (.74, .12, .07), .52, .11),
        ("wh_door", (.57, .61, .60), .68, .25), ("wh_stage_steel", (.53, .59, .59), .57, .34),
        ("wh_charge", (.39, .77, .48), .61, 0),
    ):
        mat = ET.SubElement(asset, "material", name=name, rgba=numbers(rgb if len(rgb) == 4 else (*rgb, 1)),
                            roughness=str(rough), metallic=str(metal))
        if name in ("wh_lamp", "wh_charge"):
            mat.set("emission", "1.5" if name == "wh_lamp" else ".55")
        if name in ("wh_carton", "wh_carton_dark"):
            mat.set("texture", "wh_kraft")
            mat.set("texrepeat", "1.4 1.4")

    # Print reproducible stock and dock signs without using reference photographs as textures.
    signs = {
        "dock": ("DOCK 02", "OUTBOUND / KEEP CLEAR"),
        "charge_sign": ("AMR  /  01", "CHARGING POINT"),
        "workcell": ("H-02", "TOTE TRANSFER"),
        "rack_e1": ("A 01", "PALLET STORAGE"),
        "rack_e2": ("A 02", "PALLET STORAGE"),
        "rack_n": ("B 01", "OUTBOUND BUFFER"),
        "shipping": ("LOT  08-24", "OUTBOUND   /   012"),
    }
    for name, (heading, subtitle) in signs.items():
        pixels = Image.new("RGB", (384, 168), "#e6e5db")
        draw = ImageDraw.Draw(pixels)
        draw.rectangle((8, 8, 375, 160), outline="#242d32", width=4)
        draw.text((24, 18), heading, font_size=48, fill="#182930")
        draw.text((24, 78), subtitle, font_size=25, fill="#182930")
        if name == "shipping":
            for index in (0, 2, 3, 5, 8, 9, 11, 12, 14, 17, 19, 20, 22, 23, 26, 28, 29, 31):
                draw.rectangle((27 + 8*index, 118, 29 + 8*index, 148), fill="#182930")
        if name.startswith("rack_") or name == "shipping":
            # The aisle-facing surface uses the box's local -X UV coordinates.
            pixels = ImageOps.mirror(pixels)
        target = HERE / f"sign_{name}.png"
        pixels.save(target)
        texture = f"wh_sign_{name}"
        ET.SubElement(asset, "texture", name=texture, type="2d", file=Path(os.path.relpath(target, out)).as_posix())
        ET.SubElement(asset, "material", name=texture, texture=texture, rgba="1 1 1 1", roughness=".85")


def hall(world):
    """A 9 x 8 m bay of a high-bay warehouse: floor, walls, roof, safety markings."""
    box(world, "wh_floor", (.5, 0, -.004), (4.5, 4.0, .005), "wh_floor", group=2)
    for name, pos, half in (("wh_wall_e", (5.0, 0, 3.0), (.05, 4.0, 3.0)), ("wh_wall_w", (-4.0, 0, 3.0), (.05, 4.0, 3.0)),
                            ("wh_wall_n", (.5, 4.0, 3.0), (4.5, .05, 3.0)), ("wh_wall_s", (.5, -4.0, 3.0), (4.5, .05, 3.0))):
        box(world, name, pos, half, "wh_wall")
    for name, pos, half in (("wh_band_e", (4.94, 0, .28), (.01, 4.0, .28)), ("wh_band_w", (-3.94, 0, .28), (.01, 4.0, .28)),
                            ("wh_band_n", (.5, 3.94, .28), (4.5, .01, .28)), ("wh_band_s", (.5, -3.94, .28), (4.5, .01, .28))):
        box(world, name, pos, half, "wh_wall_band")
    box(world, "wh_roof", (.5, 0, 6.05), (4.5, 4.0, .05), "wh_ceiling")
    for index, y in enumerate(np.arange(-3.6, 3.61, .60)):
        box(world, f"wh_roof_purlin_{index}", (.5, y, 5.936), (4.42, .028, .064), "wh_roof_rib")
    # Floor markings (100 mm yellow lines): the robot cell and the AMR stop box, a green walkway.
    line = .05
    def outline(name, x0, x1, y0, y1):
        box(world, f"{name}_a", ((x0+x1)/2, y0, .0015), ((x1-x0)/2, line, .0015), "wh_safety", group=2)
        box(world, f"{name}_b", ((x0+x1)/2, y1, .0015), ((x1-x0)/2, line, .0015), "wh_safety", group=2)
        box(world, f"{name}_c", (x0, (y0+y1)/2, .0015), (line, (y1-y0)/2, .0015), "wh_safety", group=2)
        box(world, f"{name}_d", (x1, (y0+y1)/2, .0015), (line, (y1-y0)/2, .0015), "wh_safety", group=2)
    outline("wh_cell", -.70, .30, -1.70, .70)
    outline("wh_amr_box", .30, 1.20, -.40, .40)
    box(world, "wh_walkway", (-1.6, 0, .0012), (.45, 3.9, .0012), "wh_walkway", group=2)
    for index, x in enumerate(np.arange(-1.96, 2.64, .34)):
        box(world, f"wh_crossing_{index}", (x, 2.08, .0019), (.092, .38, .0012), "wh_paint", group=2)
    for index, y in enumerate((-2.05, 1.55, 3.12)):
        box(world, f"wh_sawcut_{index}", (1.52, y, .00101), (2.65, .003, .00006), "wh_joint", group=2)
    # Guard posts at the cell corners.
    for i, (x, y) in enumerate(((-.70, .70), (-.70, -1.70), (.30, .70))):
        ET.SubElement(world, "geom", name=f"wh_post_{i}", type="cylinder", pos=numbers((x, y, .55)),
                      size=".05 .55", material="wh_guard", contype="1", conaffinity="1")


def dock(world):
    """Dock door, building structure and charging station behind the operating cell."""
    for i, x in enumerate((-3.62, .08, 3.15)):
        box(world, f"wh_column_{i}", (x, 3.78, 3.), (.09, .13, 3.), "wh_column")
        box(world, f"wh_roof_beam_{i}", (x, 0, 5.72), (.09, 3.96, .13), "wh_column")
    box(world, "wh_conduit", (.49, 3.87, 3.74), (4.39, .034, .024), "wh_lamp_body")
    box(world, "wh_dock_frame", (-1.81, 3.90, 1.60), (1.18, .065, 1.60), "wh_lamp_body")
    for i in range(15):
        z = .108 + i * .209
        box(world, f"wh_dock_slat_{i}", (-1.81, 3.82, z), (1.12, .039, .099), "wh_door")
    box(world, "wh_dock_sign", (-1.81, 3.85, 3.46), (.34, .012, .146), "wh_sign_dock")
    box(world, "wh_charge_base", (3.15, 2.99, .12), (.30, .23, .12), "wh_lamp_body")
    box(world, "wh_charge_cabinet", (3.15, 3.13, .61), (.19, .14, .52), "wh_door")
    box(world, "wh_charge_socket", (3.15, 2.982, .40), (.09, .012, .075), "wh_lamp_body")
    box(world, "wh_charge_status", (3.15, 2.982, .97), (.076, .012, .015), "wh_charge")
    box(world, "wh_charge_sign", (3.15, 3.62, 1.48), (.25, .025, .108), "wh_sign_charge_sign")
    box(world, "wh_workcell_sign", (.08, 3.63, 1.71), (.19, .025, .083), "wh_sign_workcell")
    x, y = (-.47, 3.78)
    ET.SubElement(world, "geom", name="wh_extinguisher", type="cylinder", pos=numbers((x, y, .77)),
                  size=".086 .23", material="wh_red", contype="0", conaffinity="0")
    box(world, "wh_extinguisher_handle", (x, y, 1.025), (.065, .028, .02), "wh_lamp_body")
    box(world, "wh_extinguisher_id", (x, y - .085, .81), (.041, .008, .053), "wh_paper")
    for i, x in enumerate((2.45, 3.05, 3.65)):
        box(world, f"wh_aisle_guard_post_{i}", (x, 1.61, .46), (.046, .046, .46), "wh_guard")
    for i, z in enumerate((.32, .80)):
        box(world, f"wh_aisle_guard_rail_{i}", (3.05, 1.61, z), (.63, .035, .039), "wh_guard")


def racking(world):
    """Pallet racking along the east wall and the far end: set dressing, out of reach."""
    def bay(name, x, y, yaw):
        frame = ET.SubElement(world, "frame", pos=numbers((x, y, 0)), quat=numbers((np.cos(yaw/2), 0, 0, np.sin(yaw/2))))
        for i, dy in enumerate((-1.35, 1.35)):
            for j, dx in enumerate((-.5, .5)):
                box(frame, f"{name}_up_{i}_{j}", (dx, dy, 2.25), (.045, .045, 2.25), "wh_upright")
                box(frame, f"{name}_shoe_{i}_{j}", (dx, dy, .018), (.081, .079, .017), "wh_lamp_body")
                box(frame, f"{name}_toe_{i}_{j}", (dx, dy, .155), (.067, .066, .137), "wh_beam")
        for k, z in enumerate((1.5, 3.0, 4.4)):
            for j, dx in enumerate((-.5, .5)):
                box(frame, f"{name}_beam_{k}_{j}", (dx, 0, z), (.03, 1.32, .06), "wh_beam")
            for i, dy in enumerate((-1.32, 1.32)):
                box(frame, f"{name}_brace_{k}_{i}", (0, dy, z - .70), (.82, .019, .018), "wh_column",
                    quat=(.887, 0, (-1)**k * .462, 0))
        box(frame, f"{name}_sign", (-.546, -.99, 2.98), (.012, .22, .096), f"wh_sign_{name[3:]}")
        for k, z in enumerate((0., 1.56, 3.06)):
            for p, dy in enumerate((-.68, .68)):
                label = f"{name}_{k}_{p}"
                for i, slat_y in enumerate((-.46, -.23, 0, .23, .46)):
                    box(frame, f"{label}_deck_{i}", (0, dy + slat_y, z + .113), (.50, .101, .017), "wh_pallet")
                for i, stringer_x in enumerate((-.41, 0, .41)):
                    box(frame, f"{label}_skid_{i}", (stringer_x, dy, z + .048), (.052, .56, .047), "wh_pallet")
                h = (.29, .37, .25)[(k + p) % 3]
                for j in range(2 if (k + p) % 3 else 3):
                    for i, carton_y in enumerate((-.283, .283)):
                        carton_z = z + .131 + (j + .5) * h
                        tint = "wh_carton" if (i + j + p) % 3 else "wh_carton_dark"
                        box(frame, f"{label}_carton_{j}_{i}", (0, dy + carton_y, carton_z),
                            (.461, .279, h / 2 - .003), tint)
                        box(frame, f"{label}_tape_{j}_{i}", (-.462, dy + carton_y, carton_z),
                            (.001, .019, h / 2 - .003), "wh_tape")
                if (k + p) % 3:
                    for i in range(3):
                        box(frame, f"{label}_wrap_{i}", (-.465 - .001*i, dy, z + .22 + i*.13),
                            (.001, .566, .064), "wh_wrap")
                box(frame, f"{label}_ship_label", (-.470, dy + .215, z + .30), (.002, .063, .027), "wh_sign_shipping")
    bay("wh_rack_e1", 4.3, -1.5, 0.)
    bay("wh_rack_e2", 4.3, 1.5, 0.)
    bay("wh_rack_n", 1.4, 3.3, np.pi/2)


def lights(world):
    # Linear high bays with overlapping pools. One offset row shapes the workcell's contact shadows.
    for i, x in enumerate((-2.45, .48, 3.42)):
        for j, y in enumerate((-2.16, .02, 2.20)):
            name = f"high_bay_{i}_{j}"
            box(world, f"{name}_housing", (x, y, 5.38), (.070, .81, .043), "wh_lamp_body")
            box(world, f"{name}_lens", (x, y, 5.332), (.053, .786, .006), "wh_lamp")
            for end, dy in enumerate((-.67, .67)):
                box(world, f"{name}_stem_{end}", (x, y + dy, 5.665), (.009, .009, .243), "wh_column")
                ET.SubElement(world, "light", name=f"{name}_{end}", pos=numbers((x, y + dy*.7, 5.30)),
                              dir="0 0 -1", type="spot", cutoff="78", softness=".68",
                              diffuse=".78 .80 .79", intensity="177000", bulbradius=".54",
                              castshadow=str((i, j, end) in ((1, 1, 0), (0, 1, 1))).lower())
    ET.SubElement(world, "light", name="gi_wh_deck", pos="-1.35 1.2 2.25", dir=".58 -.56 -.48",
                  type="spot", cutoff="85", exponent="1", diffuse=".72 .75 .75",
                  intensity="75000", castshadow="false")
    # Omnidirectional fill approximates the wall/floor bounce without spot cutoffs across the walls.
    for i, x in enumerate((-2.1, .5, 3.1)):
        for j, y in enumerate((-1.70, 1.70)):
            ET.SubElement(world, "light", name=f"gi_wh_bounce_{i}_{j}", pos=numbers((x, y, 3.92)),
                          type="point", diffuse=".62 .65 .66", intensity="168000", castshadow="false")


def camera(world, name, eye, look, fovy):
    eye, look = np.asarray(eye, float), np.asarray(look, float)
    f = look - eye
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r)
    u = np.cross(r, f); u /= np.linalg.norm(u)
    ET.SubElement(world, "camera", name=name, pos=numbers(eye), xyaxes=numbers((*r, *u)), fovy=str(fovy))


def staging_stand(world):
    """A plain steel staging table (0.36 x 0.36 m, top at deck height) with a floor placard."""
    x, y = STAGE_XY
    box(world, "wh_stage_top", (x, y, DECK - .01), (.18, .18, .01), "wh_stage_steel", collision=True)
    box(world, "wh_stage_lip", (x, y, DECK - .025), (.17, .17, .005), "wh_lamp_body")
    for i, (dx, dy) in enumerate(((-.16, -.16), (-.16, .16), (.16, -.16), (.16, .16))):
        box(world, f"wh_stage_leg_{i}", (x + dx, y + dy, (DECK - .02)/2), (.015, .015, (DECK - .02)/2), "wh_lamp_body",
            collision=True)
    box(world, "wh_stage_mark", (x, y, .0016), (.21, .21, .0012), "wh_safety", group=2)


def build(variant="base"):
    out = HERE if variant == "base" else HERE / variant
    out.mkdir(exist_ok=True)
    lib = AssetLibrary(REPO / "assets/warehouse")
    scene = ET.Element("mujoco", model="warehouse_v0" if variant == "base" else f"warehouse_v0_{variant}")
    # Store contact model: with MuJoCo's defaults a pushed tote tipped where statics says it slides
    # (rrl.assets.physics, tote_a/c); with these settings tilt and push match within 1 degree.
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    finishes(assets, out)
    hall(world)
    dock(world)
    racking(world)
    lights(world)
    objects = []

    def place(asset, name, pos, *, dynamic=False, yaw=0):
        body = lib.place(scene, asset, name, pos, dynamic=dynamic, yaw=yaw, file_base=out)
        if dynamic:
            half = (np.array(lib.meta(asset)["dimensions_m"])/2).round(5).tolist()
            objects.append(dict(name=name, half_extents=half))
        return body

    place("amr_rack", "amr", (AMR_X, 0, 0))
    place("roller_conveyor", "conveyor", (*CONVEYOR_INLET, 0), yaw=-90)
    tote = lib.meta("tote_a")["dimensions_m"]
    slots = TOTE_SLOTS
    place("tote_a", "tote_a", (*slots[4][:2], DECK + tote[2]/2), dynamic=True)
    # A second tote on the lower deck must stay where it is.
    place("tote_c", "tote_c", (AMR_X + .06, 0, .43 + tote[2]/2), dynamic=True)
    on_rollers = DECK + tote[2]/2
    turned = [float(np.cos(-np.pi/4)), 0., 0., float(np.sin(-np.pi/4))]     # long axis across the conveyor
    # Explicit, stratified start poses: the 10 states cover all 9 slots and the yaw range's edges
    # (random slot draws covered only 4 of 9; Codex review C1-04).
    states = {}
    for i, state in enumerate(STATES):
        x, y, _ = slots[i % len(slots)]
        half = np.radians(YAWS_DEG[(i + i // len(slots)) % 3]) / 2      # state 10 must not repeat state 1
        states[state] = {"tote_a": [x, y, DECK + tote[2]/2, float(np.cos(half)), 0., 0., float(np.sin(half))]}
    def tote_b_states(base_y, y_steps, seed):
        """The other tote's pose per state: y from y_steps, x within +-8 mm, yaw within +-3 deg of
        across-the-line (independent review: it sat in exactly the same place in all ten states)."""
        rng = np.random.default_rng(seed)
        for i, state in enumerate(STATES):
            dyaw = np.radians(-90 + rng.uniform(-3, 3)) / 2
            states[state]["tote_b"] = [round(float(CONVEYOR_INLET[0] + rng.uniform(-.008, .008)), 5),
                                       base_y + y_steps[(i + i // 3) % len(y_steps)], on_rollers,
                                       float(np.cos(dyaw)), 0., 0., float(np.sin(dyaw))]

    if variant == "queue":
        place("tote_b", "tote_b", (CONVEYOR_INLET[0], QUEUE_Y, on_rollers), dynamic=True, yaw=-90)
        # Only ever further down the line than QUEUE_Y, so the free stretch (judged up to QUEUE_Y + 0.10)
        # is never smaller than the region says.
        tote_b_states(QUEUE_Y, (0., -.01, -.02), 71)
    if variant == "crowded":
        place("tote_b", "tote_b", (CONVEYOR_INLET[0], CROWDED_Y, on_rollers), dynamic=True, yaw=-90)
        # 0-2 cm further down than CROWDED_Y: the reference reads the tote's position and pushes the same
        # 16 cm, so the pushed tote ends at least as far past DOWNSTREAM_Y as before.
        tote_b_states(CROWDED_Y, (0., -.01, -.02), 72)
    if variant == "branch":
        staging_stand(world)
        # tote_b blocks the inlet (where the new tote would go) or waits further down the line, wholly
        # past the judged inlet zone (y >= -0.94): at -0.95 it reached 9 cm into it (independent review).
        place("tote_b", "tote_b", (CONVEYOR_INLET[0], -1.08, on_rollers), dynamic=True, yaw=-90)
        for first, second in BRANCH_PAIRS:
            states[second]["tote_a"] = list(states[first]["tote_a"])
            assert (first in BLOCKED) != (second in BLOCKED)
        for state in STATES:
            y = TOTE_ON_CONVEYOR[1] if state in BLOCKED else -1.08
            states[state]["tote_b"] = [CONVEYOR_INLET[0], y, on_rollers, *turned]

    camera(world, "overview", (-1.3, 1.2, 1.9), (.35, -.25, .8), 55)
    camera(world, "review_cell", (-1.6, -.9, 1.7), (.30, -.25, .80), 55)
    camera(world, "review_amr", (.10, 1.3, 1.5), (.60, -.10, .80), 60)
    camera(world, "review_conveyor", (.9, -1.6, 1.4), (-.05, -.40, .80), 60)
    camera(world, "review_top", (.15, -.25, 3.2), (.15, -.30, .3), 70)
    camera(world, "review_hall", (-3.5, -3.3, 3.0), (1.5, .5, 1.2), 62)
    camera(world, "review_high_bay", (-3.5, -3.3, 3.1), (1.5, .5, 2.3), 67)

    conveyor = lib.meta("roller_conveyor")
    rollers = [f"conveyor_roller_{i:02d}" for i in range(len(np.arange(.05, conveyor["dimensions_m"][0] - .02,
                                                                       conveyor["roller_pitch_m"])))]
    # Half-width of the placement region: the rollers' own span minus 2 mm. The guide-rail face (239 mm)
    # let a tote leaning on the frame count as placed (Codex review C1-01).
    inner = conveyor["inner_width_m"]/2 - .002
    x0, y0 = CONVEYOR_INLET
    region = lambda lo, hi: {"min": np.round(lo, 5).tolist(), "max": np.round(hi, 5).tolist()}
    config = dict(
        # Raised two-hand standby: TCPs at (0.40, +/-0.18, 0.95), pointing down tipped 10 degrees forward
        # (direct IK). From the model's ready pose (hands low and wide, right hand 9 cm from a tote
        # waiting on the conveyor) the first reach swept that tote off its place (warehouse v8).
        initial_joints={"leg_joint1": .30, "leg_joint2": .60, "leg_joint3": .30,
                        "head_joint1": 0., "head_joint2": .45, **STANDBY},
        cameras={"head": {"mount": {"fovy": 60}}},
        layout={"objects": ["tote_a"], "slots": slots, "yaw_deg": 4, "states": states},
        regions={
            # Inlet zone: the first 0.7 m of rollers between the guide rails.
            "conveyor_inlet": region([x0 - inner, y0 - .70, DECK - .002], [x0 + inner, y0 - .015, DECK + tote[2] + .02]),
            # Support slab just under the roller tops (supported_by needs the centre above it).
            "conveyor_rollers": region([x0 - inner, y0 - .70, DECK - .04], [x0 + inner, y0 - .015, DECK - .001]),
        },
        surfaces={"conveyor_rollers": rollers},
        objects=objects,
        handoff={"amr_deck_m": DECK, "place_xy_m": list(TOTE_ON_CONVEYOR), "place_yaw_rad": -np.pi/2,
                 "grip_rim": lib.meta("tote_a")["grip_rim_m"]},
    )
    if variant == "queue":
        # The free stretch of the inlet in front of the waiting tote (its near edge at QUEUE_Y + 0.10).
        config["regions"]["inlet_free"] = region([x0 - inner, QUEUE_Y + .10, DECK - .002],
                                                 [x0 + inner, y0 - .015, DECK + tote[2] + .02])
    if variant == "crowded":
        config["regions"]["conveyor_downstream"] = region([x0 - inner, y0 - 1.15, DECK - .002],
                                                          [x0 + inner, DOWNSTREAM_Y, DECK + tote[2] + .02])
        config["handoff"]["crowded_y_m"] = CROWDED_Y
    if variant == "branch":
        sx, sy = STAGE_XY
        config["regions"]["staging_top"] = region([sx - .18, sy - .18, DECK - .002], [sx + .18, sy + .18, DECK + tote[2] + .02])
        config["regions"]["staging_surface"] = region([sx - .18, sy - .18, DECK - .04], [sx + .18, sy + .18, DECK - .001])
        config["surfaces"]["staging_surface"] = "wh_stage_top"
        config["handoff"].update(stage_xy_m=list(TOTE_ON_STAGE), stage_yaw_rad=np.pi/2, blocked_states=BLOCKED)
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(out/"scene.xml", encoding="utf-8", xml_declaration=True)
    note = ("# Tote hand-off cell (Agility Digit x GXO). Robot at the origin facing +X; AMR in front, roller\n"
            f"# conveyor inlet on the right running toward -Y. Variant: {variant}. Generated by scenes/warehouse_v0/build.py.\n")
    (out/"layout.yaml").write_text(note + yaml.safe_dump(config, sort_keys=False, default_flow_style=None),
                                   encoding="utf-8")


if __name__ == "__main__":
    for name in VARIANTS:
        build(name)
