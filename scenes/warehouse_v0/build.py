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
    from PIL import Image
    floor = REPO / "assets/third_party/ambientcg_concrete034"
    for role, file in (("rgb", "color.jpg"), ("roughness", "roughness.jpg"), ("normal", "normalgl.jpg")):
        target = HERE / f"floor_{role}.png"
        # Always regenerate (deterministic): a copy truncated by an interrupted pull was once committed.
        Image.open(floor / file).convert("RGB").save(target, optimize=True)
        ET.SubElement(asset, "texture", name=f"wh_floor_{role}", type="2d",
                      file=Path(os.path.relpath(target, out)).as_posix())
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


def staging_stand(world):
    """A plain steel staging table (0.36 x 0.36 m, top at deck height) with a floor placard."""
    x, y = STAGE_XY
    box(world, "wh_stage_top", (x, y, DECK - .01), (.18, .18, .01), "wh_upright", collision=True)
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
