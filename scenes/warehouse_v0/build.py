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
# Tote centres on the deck. At x = 0.52 lifting the pinched tote 8 cm failed IK (warehouse_v2, amr_01).
TOTE_SLOTS = [[x, y, DECK] for x in (.46, .48, .50) for y in (-.03, 0., .03)]
# The waist turns about an axis near (0.16, 0) (tools/waist_carry): a tote held 0.34 m in front of it
# swings to (0.168, -0.340) when the waist turns to -1.55 rad. The conveyor's centre line sits on that
# swing; its inlet legs stay 5 cm clear of the chassis wheels (tools reach / extents, 2026-11-24).
CONVEYOR_INLET = (.168, -.24)   # inlet end of the conveyor; it runs toward -Y
TOTE_ON_CONVEYOR = (.168, -.38) # where the reference sets the tote down (0.38 m in front of the waist axis)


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


def finishes(asset):
    # MuJoCo reads PNG, not JPEG: convert the ambientCG originals (kept unchanged) into the scene folder.
    from PIL import Image
    floor = REPO / "assets/third_party/ambientcg_concrete034"
    for role, file in (("rgb", "color.jpg"), ("roughness", "roughness.jpg"), ("normal", "normalgl.jpg")):
        target = HERE / f"floor_{role}.png"
        Image.open(floor / file).convert("RGB").save(target, optimize=True)
        ET.SubElement(asset, "texture", name=f"wh_floor_{role}", type="2d", file=target.name)
    floor_mat = ET.SubElement(asset, "material", name="wh_floor", rgba=".95 .95 .93 1", roughness=".7",
                              texrepeat=".5 .5", texuniform="true")
    for role in ("rgb", "roughness", "normal"):
        ET.SubElement(floor_mat, "layer", role=role, texture=f"wh_floor_{role}")
    for name, rgb, rough, metal in (
        ("wh_wall", (.72, .75, .78), .8, .1), ("wh_wall_band", (.20, .32, .48), .6, .2),
        ("wh_ceiling", (.55, .57, .60), .7, .4), ("wh_safety", (.95, .76, .08), .55, 0),
        ("wh_walkway", (.22, .45, .30), .6, 0), ("wh_upright", (.12, .30, .62), .4, .5),
        ("wh_beam", (.93, .45, .08), .45, .4), ("wh_pallet", (.62, .48, .30), .85, 0),
        ("wh_carton", (.70, .55, .38), .85, 0), ("wh_carton_dark", (.55, .42, .29), .9, 0),
        ("wh_wrap", (.86, .88, .90, .22), .2, 0), ("wh_lamp", (.96, .97, 1.0), .3, 0),
        ("wh_lamp_body", (.30, .32, .34), .4, .6), ("wh_guard", (.95, .76, .08), .4, .3),
    ):
        # Stretch wrap is see-through film; everything else is opaque.
        mat = ET.SubElement(asset, "material", name=name, rgba=numbers(rgb if len(rgb) == 4 else (*rgb, 1)),
                            roughness=str(rough), metallic=str(metal))
        if name == "wh_lamp":
            mat.set("emission", "1")


def hall(world):
    """A 9 x 8 m bay of a high-bay warehouse: floor, walls, roof, safety markings."""
    box(world, "wh_floor", (.5, 0, -.004), (4.5, 4.0, .005), "wh_floor", group=2)
    for name, pos, half in (("wh_wall_e", (5.0, 0, 3.0), (.05, 4.0, 3.0)), ("wh_wall_w", (-4.0, 0, 3.0), (.05, 4.0, 3.0)),
                            ("wh_wall_n", (.5, 4.0, 3.0), (4.5, .05, 3.0)), ("wh_wall_s", (.5, -4.0, 3.0), (4.5, .05, 3.0))):
        box(world, name, pos, half, "wh_wall")
    for name, pos, half in (("wh_band_e", (4.94, 0, .6), (.01, 4.0, .6)), ("wh_band_w", (-3.94, 0, .6), (.01, 4.0, .6)),
                            ("wh_band_n", (.5, 3.94, .6), (4.5, .01, .6)), ("wh_band_s", (.5, -3.94, .6), (4.5, .01, .6))):
        box(world, name, pos, half, "wh_wall_band")
    box(world, "wh_roof", (.5, 0, 6.05), (4.5, 4.0, .05), "wh_ceiling")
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
    # Guard posts at the cell corners.
    for i, (x, y) in enumerate(((-.70, .70), (-.70, -1.70), (.30, .70))):
        ET.SubElement(world, "geom", name=f"wh_post_{i}", type="cylinder", pos=numbers((x, y, .55)),
                      size=".05 .55", material="wh_guard", contype="1", conaffinity="1")


def racking(world):
    """Pallet racking along the east wall and the far end: set dressing, out of reach."""
    def bay(name, x, y, yaw):
        frame = ET.SubElement(world, "frame", pos=numbers((x, y, 0)), quat=numbers((np.cos(yaw/2), 0, 0, np.sin(yaw/2))))
        for i, dy in enumerate((-1.35, 1.35)):
            for j, dx in enumerate((-.5, .5)):
                box(frame, f"{name}_up_{i}_{j}", (dx, dy, 2.25), (.045, .045, 2.25), "wh_upright")
        for k, z in enumerate((1.5, 3.0, 4.4)):
            for j, dx in enumerate((-.5, .5)):
                box(frame, f"{name}_beam_{k}_{j}", (dx, 0, z), (.03, 1.32, .06), "wh_beam")
        for k, z in enumerate((0., 1.56, 3.06)):
            for p, dy in enumerate((-.68, .68)):
                box(frame, f"{name}_pal_{k}_{p}", (0, dy, z + .07), (.50, .60, .07), "wh_pallet")
                h = (.55, .75, .45)[(k + p) % 3]
                box(frame, f"{name}_load_{k}_{p}", (0, dy, z + .14 + h/2), (.48, .58, h/2),
                    "wh_carton" if (k + p) % 2 else "wh_carton_dark")
                box(frame, f"{name}_wrap_{k}_{p}", (-.485, dy, z + .14 + h/2), (.003, .585, h/2 - .01), "wh_wrap")
    bay("wh_rack_e1", 4.3, -1.5, 0.)
    bay("wh_rack_e2", 4.3, 1.5, 0.)
    bay("wh_rack_n", 1.4, 3.3, np.pi/2)


def lights(world):
    # High-bay luminaires (round, ~5000 K) under the roof. Each casts from a spot just below its lens;
    # "gi_" fills stand in for light bounced off the floor, walls and racking in the rasteriser only
    # (rrl.sim.quality skips them).
    for i, (x, y) in enumerate(((.3, -.6), (.3, 1.6), (2.6, -.6), (2.6, 1.6), (-1.8, -.6), (-1.8, 1.6))):
        ET.SubElement(world, "geom", name=f"wh_lamp_body_{i}", type="cylinder", pos=numbers((x, y, 5.30)),
                      size=".26 .08", material="wh_lamp_body", contype="0", conaffinity="0")
        ET.SubElement(world, "geom", name=f"wh_lamp_lens_{i}", type="cylinder", pos=numbers((x, y, 5.215)),
                      size=".24 .005", material="wh_lamp", contype="0", conaffinity="0")
        ET.SubElement(world, "light", name=f"high_bay_{i}", pos=numbers((x, y, 5.15)), dir="0 0 -1", type="spot",
                      diffuse=".55 .56 .58", specular=".1 .1 .1", intensity="450000", cutoff="70", exponent="2",
                      bulbradius=".24", castshadow=str(i < 2).lower())
    for i, (x, y) in enumerate(((-1.2, -2.2), (-1.2, 1.8), (1.8, -2.2), (1.8, 2.0), (-2.8, 0.), (3.4, 0.))):
        ET.SubElement(world, "light", name=f"gi_fill_{i}", pos=numbers((x, y, 3.0)), dir="0 0 -1", type="spot",
                      diffuse=".34 .34 .35", specular="0 0 0", intensity="400000", cutoff="88", exponent="1",
                      castshadow="false")
    ET.SubElement(world, "light", name="gi_bounce", pos="0 0 1.2", dir="0 0 1", type="spot", diffuse=".25 .25 .25",
                  specular="0 0 0", intensity="600000", cutoff="88", exponent="1", castshadow="false")


def camera(world, name, eye, look, fovy):
    eye, look = np.asarray(eye, float), np.asarray(look, float)
    f = look - eye
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r)
    u = np.cross(r, f); u /= np.linalg.norm(u)
    ET.SubElement(world, "camera", name=name, pos=numbers(eye), xyaxes=numbers((*r, *u)), fovy=str(fovy))


def build():
    lib = AssetLibrary(REPO / "assets/warehouse")
    scene = ET.Element("mujoco", model="warehouse_v0")
    # Store contact model: with MuJoCo's defaults a pushed tote tipped where statics says it slides
    # (rrl.assets.physics, tote_a/c); with these settings tilt and push match within 1 degree.
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    finishes(assets)
    hall(world)
    racking(world)
    lights(world)
    objects = []

    def place(asset, name, pos, *, dynamic=False, yaw=0):
        body = lib.place(scene, asset, name, pos, dynamic=dynamic, yaw=yaw, file_base=HERE)
        if dynamic:
            half = (np.array(lib.meta(asset)["dimensions_m"])/2).round(5).tolist()
            objects.append(dict(name=name, half_extents=half))
        return body

    place("amr_rack", "amr", (AMR_X, 0, 0))
    place("roller_conveyor", "conveyor", (*CONVEYOR_INLET, 0), yaw=-90)
    tote = lib.meta("tote_a")["dimensions_m"]
    place("tote_a", "tote_a", (*TOTE_SLOTS[4][:2], DECK + tote[2]/2), dynamic=True)
    # A second tote on the lower deck must stay where it is.
    place("tote_c", "tote_c", (AMR_X + .06, 0, .43 + tote[2]/2), dynamic=True)

    camera(world, "overview", (-1.3, 1.2, 1.9), (.35, -.25, .8), 55)
    camera(world, "review_cell", (-1.6, -.9, 1.7), (.30, -.25, .80), 55)
    camera(world, "review_amr", (.10, 1.3, 1.5), (.60, -.10, .80), 60)
    camera(world, "review_conveyor", (.9, -1.6, 1.4), (-.05, -.40, .80), 60)
    camera(world, "review_top", (.15, -.25, 3.2), (.15, -.30, .3), 70)
    camera(world, "review_hall", (-3.5, -3.3, 3.0), (1.5, .5, 1.2), 62)

    conveyor = lib.meta("roller_conveyor")
    rollers = [f"conveyor_roller_{i:02d}" for i in range(len(np.arange(.05, conveyor["dimensions_m"][0] - .02,
                                                                       conveyor["roller_pitch_m"])))]
    inner = conveyor["inner_width_m"]/2 + .025 - .012 - .004     # guide rail inner face
    x0, y0 = CONVEYOR_INLET
    region = lambda lo, hi: {"min": np.round(lo, 5).tolist(), "max": np.round(hi, 5).tolist()}
    config = dict(
        initial_joints={"leg_joint1": .30, "leg_joint2": .60, "leg_joint3": .30,
                        "head_joint1": 0., "head_joint2": .45},
        cameras={"head": {"mount": {"fovy": 60}}},
        layout={"objects": ["tote_a"], "slots": TOTE_SLOTS, "yaw_deg": 4},
        regions={
            # Inlet zone: the first 0.7 m of rollers between the guide rails.
            "conveyor_inlet": region([x0 - inner, y0 - .70, DECK - .002], [x0 + inner, y0 - .03, DECK + tote[2] + .02]),
            # Support slab just under the roller tops (supported_by needs the centre above it).
            "conveyor_rollers": region([x0 - inner, y0 - .70, DECK - .04], [x0 + inner, y0 - .03, DECK - .001]),
        },
        surfaces={"conveyor_rollers": rollers},
        objects=objects,
        handoff={"amr_deck_m": DECK, "place_xy_m": list(TOTE_ON_CONVEYOR), "place_yaw_rad": -np.pi/2,
                 "grip_rim": lib.meta("tote_a")["grip_rim_m"]},
    )
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(HERE/"scene.xml", encoding="utf-8", xml_declaration=True)
    note = ("# Tote hand-off cell (Agility Digit x GXO). Robot at the origin facing +X; AMR in front, roller\n"
            "# conveyor inlet on the right running toward -Y. Generated by scenes/warehouse_v0/build.py.\n")
    (HERE/"layout.yaml").write_text(note + yaml.safe_dump(config, sort_keys=False, default_flow_style=None),
                                    encoding="utf-8")


if __name__ == "__main__":
    build()
