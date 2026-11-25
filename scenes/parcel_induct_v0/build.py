"""Parcel induction station at a sorting centre. Regenerate with python -m scenes.parcel_induct_v0.build.

Coordinates in metres. Galbot faces +X. A belt conveyor runs along +Y in front of it, with a yellow
induction frame on the belt and a scanner hood downstream. Parcels arrive on the infeed table to the
robot's right. Layout distances reuse what the store scene proved reachable.
"""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml

from rrl.assets.library import AssetLibrary
from scenes.parcel_induct_v0.fitout import hall
from scenes.pharmacy_v0.shopfit import numbers

HERE = Path(__file__).resolve().parent
PARCEL = Path(__file__).resolve().parents[2] / "assets" / "parcel"
BELT_X, BELT_Y = .77, -.17          # belt centre; its near edge is at x = 0.56
TABLE = (.31, -.70)        # x edge 0.51 clears the conveyor; inner y edge -0.50 clears the elbow
TARGET = "parcel_01"
ITEMS = ["parcel_01", "parcel_02"]          # target and neighbouring carton (tail 4471)
SLOTS_Y = [-.61, -.77]           # 160 mm pitch: the open fingers keep ~2 cm from the neighbour
ZONE = {"x": (.64, .96), "y": (-.33, -.01)}     # induction frame painted on the belt

# Right arm raised and drawn in (TCP at 0.38, -0.30, 1.18 m, solved by tools/arm_pose.py) so the
# head camera sees the work surface instead of the default ready pose's forearm.
TUCKED_RIGHT = {"right_arm_joint1": .3935, "right_arm_joint2": -1.4879, "right_arm_joint3": .1439, "right_arm_joint4": 2.4436,
                        "right_arm_joint5": 2.6955, "right_arm_joint6": -.5051, "right_arm_joint7": -.2}

def induction_frame(world, top):
    # Keep the task's yellow frame on the original boundary, using fine, flush paint.
    (x0, x1), (y0, y1) = ZONE["x"], ZONE["y"]
    t, z, film = .0018, top + .00012, .00008
    for name, pos, half in (
        ("n", ((x0+x1)/2, y1, z), ((x1-x0)/2 + t, t, film)),
        ("s", ((x0+x1)/2, y0, z), ((x1-x0)/2 + t, t, film)),
        ("w", (x0, (y0+y1)/2, z), (t, (y1-y0)/2 - t, film)),
        ("e", (x1, (y0+y1)/2, z), (t, (y1-y0)/2 - t, film)),
    ):
        ET.SubElement(world, "geom", name=f"zone_{name}", type="box", pos=numbers(pos), size=numbers(half),
                      material="safety", contype="0", conaffinity="0")


def illumination(world):
    for i, y in enumerate((-.90, .95)):
        for j, x in enumerate((-.80, .85, 2.50)):
            # Emit just below the visible high-bay housing, inside the covered hall.
            ET.SubElement(world, "light", name=f"hall_overhead_{i}_{j}", pos=numbers((x, y, 3.91)),
                          dir=numbers((.18 if x < 0 else -.22, -.19 * np.sign(y), -1)),
                          type="spot", cutoff="79", diffuse=".73 .76 .78", specular=".12 .12 .12",
                          intensity="540000", bulbradius=".35", castshadow=str((i, j) == (0, 1)).lower())
    for i, direction in enumerate((".8 -.3 -.45", "-.7 .30 -.40", ".05 .4 .89")):
        ET.SubElement(world, "light", name=f"gi_hall_{i}", dir=direction, type="directional",
                      diffuse=".64 .66 .67", intensity="29000", castshadow="false")


def review_cameras(world):
    views = (
        ("overview", (-.86, -2.41, 1.98), (.62, -.36, .86), 51),
        ("review_rear_right", (-1.41, -1.99, 1.85), (.70, -.37, .81), 49),
        ("review_left_side", (.13, 2.24, 1.96), (.60, -.36, .70), 49),
        ("review_front", (2.80, .14, 1.82), (.45, -.35, .80), 59),
        ("review_top", (.63, -.50, 2.70), (.62, -.49, .73), 52),
        ("review_factory", (-2.69, -2.50, 2.11), (.93, .19, 1.76), 58),
    )
    for name, eye, look, fovy in views:
        forward = np.subtract(look, eye)
        right = np.cross(forward, [1, 0, 0] if name == "review_top" else [0, 0, 1])
        right /= np.linalg.norm(right)
        up = np.cross(right, forward)
        up /= np.linalg.norm(up)
        ET.SubElement(world, "camera", name=name, pos=numbers(eye), xyaxes=numbers((*right, *up)), fovy=str(fovy))


# Harder variants (python -m scenes.parcel_induct_v0.build writes all four; the base is the L1 scene):
#   lookalike (L2): two cartons of the same size, colour and sort code, tails 4471 / 4147; target 4471.
#   faceup (L3): the target carton lies label-down (turned 180 degrees about its long axis).
#   jam (L4): an exception parcel with a torn label sits crooked in the induction frame; a red exception
#             tray stands on the far half of the infeed table; the carton to induct waits on the near half.
VARIANTS = ("base", "lookalike", "faceup", "jam")
STATES = [f"table_{i:02d}" for i in range(1, 11)]
LOOKALIKE_SIDES = (0, 1, 1, 0, 1, 0, 0, 1, 0, 1)   # lookalike: target slot per state, 5/5, not parity
LOOKALIKE_ITEMS = ["parcel_02", "parcel_06"]      # target (4471) first, then 4147
# L2 keeps the L1 table and slots. Three look-alikes in one row did not fit the reach: with the near
# carton at y -0.555 the forearm swept it off the table as the hand slid in to the frame, y < -0.86 is
# out of reach, and a 130 mm pitch put the open fingers on the neighbours (tools/path_check, admit a2).
LOOKALIKE_TABLE, LOOKALIKE_SLOTS_Y = TABLE, SLOTS_Y
# L3 moves the infeed table 6 cm further right (same x): the upside-down hand dropped the elbow onto
# the near carton or the table top (tools/path_check); with 8 cm the far slot (-0.85) was out of reach.
FACEUP_TABLE, FACEUP_SLOTS_Y = (.31, -.76), [-.67, -.83]
JAM = "parcel_07"
TRAY_XY = (.31, -.80)            # exception tray on the far half of the infeed table (outer y -0.89 .. -0.71)
JAM_TARGET_Y = -.575             # the carton to induct waits on the near half (knuckles >= 3 cm from the tray)
TRAY_REGION_TOP = .12           # exception-tray judging region: up to 0.12 m over the tray floor
JAM_YAWS = (18, 22, 26)          # crooked across the frame (one way: the other needs another arm posture)


def _quat(yaw_deg, flipped=False):
    """wxyz: yaw about world Z, after a 180 degree turn about the body X axis if flipped (label down)."""
    h = np.radians(yaw_deg) / 2
    return [0., float(np.cos(h)), float(np.sin(h)), 0.] if flipped else [float(np.cos(h)), 0., 0., float(np.sin(h))]


def variant_states(variant, table_top, belt_top, lib):
    """Explicit, stratified start poses per initial state (x y z qw qx qy qz)."""
    rng = np.random.default_rng({"lookalike": 2, "faceup": 3, "jam": 4}[variant])
    half_z = {k: lib.meta(k)["dimensions_m"][2] / 2 for k in ("parcel_01", "parcel_02", "parcel_06", JAM)}
    x = TABLE[0] + .03
    states = {}
    for i, state in enumerate(STATES):
        poses = {}
        if variant == "lookalike":
            # The target's slot follows a fixed balanced pattern (5/5) that does not track the state
            # number's parity (independent review: it alternated, so odd/even gave the slot away).
            side = LOOKALIKE_SIDES[i]
            order = [side, 1 - side]
            for item, slot in zip(LOOKALIKE_ITEMS, order):
                yaw = float(rng.uniform(-6, 6))
                poses[item] = [round(x + float(rng.uniform(-.01, .01)), 4), LOOKALIKE_SLOTS_Y[slot],
                               round(table_top + half_z[item] + .0005, 5), *_quat(yaw)]
        elif variant == "faceup":
            # The target always waits on the near slot: picked from the far slot, the upside-down hand ended in
            # another arm posture and stopped on the belt side rail before the carton reached the belt
            # (3 of 5 far-slot starts failed the set-down in admit a8). Starts differ by position and yaw.
            target_slot = 0
            for item, slot in (("parcel_01", target_slot), ("parcel_02", 1 - target_slot)):
                yaw = float(rng.uniform(-6, 6))
                poses[item] = [round(x + float(rng.uniform(-.01, .01)), 4), FACEUP_SLOTS_Y[slot],
                               round(table_top + half_z[item] + .0005, 5), *_quat(yaw, flipped=item == TARGET)]
        else:
            yaw = float(rng.uniform(-6, 6))
            poses[TARGET] = [round(x + float(rng.uniform(-.01, .01)), 4), JAM_TARGET_Y,
                             round(table_top + half_z[TARGET] + .0005, 5), *_quat(yaw)]
            jam_yaw = JAM_YAWS[i % 3]
            poses[JAM] = [round(float(np.mean(ZONE["x"])) + float(rng.uniform(-.01, .01)), 4),
                          round(float(np.mean(ZONE["y"])) + float(rng.uniform(-.01, .01)), 4),
                          round(belt_top + half_z[JAM] + .0005, 5), *_quat(jam_yaw)]
        states[state] = poses
    return states


def build(variant="base"):
    out = HERE if variant == "base" else HERE / variant
    out.mkdir(exist_ok=True)
    lib = AssetLibrary(root=PARCEL)
    scene = ET.Element("mujoco", model="parcel_induct_v0" if variant == "base" else f"parcel_induct_v0_{variant}")
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    hall(world, assets, BELT_X, BELT_Y, HERE / "print", "../print" if variant != "base" else "print")
    objects = []

    def place(asset, name, pos, *, dynamic=False, yaw=0, quat=None):
        lib.place(scene, asset, name, pos, dynamic=dynamic, yaw=yaw, file_base=out, quat=quat)
        if dynamic:
            objects.append(dict(name=name, half_extents=(np.array(lib.meta(asset)["dimensions_m"]) / 2).round(5).tolist()))

    conveyor = lib.meta("conveyor")
    top = conveyor["belt_top_m"]
    place("conveyor", "conveyor", (BELT_X, BELT_Y, 0))
    induction_frame(world, top)
    # Parcels already travelling on the belt, outside the frame, add realism and a disturbance check.
    for i, (sku, y) in enumerate((("parcel_04", BELT_Y + .40), ("parcel_05", BELT_Y - .52), ("parcel_03", BELT_Y + .72))):
        half_z = lib.meta(sku)["dimensions_m"][2] / 2
        place(sku, f"belt_{i}", (BELT_X + .03 * (-1) ** i, y, top + half_z + .0005), dynamic=True, yaw=10 - 25 * i)
    table_top = lib.meta("infeed_table")["top_height_m"]
    table = {"lookalike": LOOKALIKE_TABLE, "faceup": FACEUP_TABLE}.get(variant, TABLE)
    place("infeed_table", "table", (*table, 0))
    items, slots_y = {"base": (ITEMS, SLOTS_Y), "lookalike": (LOOKALIKE_ITEMS, LOOKALIKE_SLOTS_Y),
                      "faceup": (ITEMS, FACEUP_SLOTS_Y), "jam": ([TARGET], [JAM_TARGET_Y])}[variant]
    for sku, y in zip(items, slots_y):
        half_z = lib.meta(sku)["dimensions_m"][2] / 2
        place(sku, sku, (TABLE[0] + .03, y, table_top + half_z + .0005), dynamic=True,
              quat=_quat(0, flipped=True) if variant == "faceup" and sku == TARGET else None)
    if variant == "jam":
        jam_half_z = lib.meta(JAM)["dimensions_m"][2] / 2
        place(JAM, JAM, (float(np.mean(ZONE["x"])), float(np.mean(ZONE["y"])), top + jam_half_z + .0005), dynamic=True)
        place("exception_tray", "tray", (*TRAY_XY, table_top))
    illumination(world)
    review_cameras(world)

    (x0, x1), (y0, y1) = ZONE["x"], ZONE["y"]
    layout = {"objects": list(items), "slots": [[TABLE[0] + .03, y, table_top] for y in slots_y], "yaw_deg": 6}
    if variant == "jam":
        layout["objects"].append(JAM)
        layout["slots"].append([round(float(np.mean(ZONE["x"])), 4), round(float(np.mean(ZONE["y"])), 4), top])
    if variant != "base":
        layout["states"] = variant_states(variant, table_top, top, lib)
    config = dict(
        initial_joints={"leg_joint1": .30, "leg_joint2": .60, "leg_joint3": .30, "head_joint1": -.85, "head_joint2": .25,
                        **TUCKED_RIGHT},
        cameras={"head": {"mount": {"fovy": 68}}},
        layout=layout,
        regions={
            "belt_surface": {"min": [round(BELT_X - conveyor["belt_width_m"]/2, 4), round(BELT_Y - conveyor["belt_length_m"]/2, 4), round(top - .02, 4)],
                             "max": [round(BELT_X + conveyor["belt_width_m"]/2, 4), round(BELT_Y + conveyor["belt_length_m"]/2, 4), top]},
            "induction_frame": {"min": [x0, y0, round(top - .002, 4)], "max": [x1, y1, round(top + .25, 4)]},
        },
        surfaces={"belt_surface": "conveyor_belt"},
        objects=objects,
        induct={"arm": "right", "zone_centre_m": [round((x0+x1)/2, 4), round((y0+y1)/2, 4)], "belt_top_m": top,
                "guard_top_m": round(top + .07, 4), "aisle_x_m": .57,
                "table_stock_top_m": round(table_top + max(lib.meta(k)["dimensions_m"][2] for k in items), 4)},
    )
    if variant == "jam":
        tray = lib.meta("exception_tray")
        floor = table_top + tray["floor_top_m"]
        (ix, iy), (tx, ty) = tray["inner_m"], TRAY_XY
        # Inside the tray's walls, from its floor up to TRAY_REGION_TOP: a parcel lying in the tray on any of
        # its long faces (at most 0.10 m tall) fits with 2 cm to spare; one lifted 2-3 cm off the floor, or
        # held over the tray, does not (independent review C7: the old 0.25 m bound accepted a parcel
        # hovering 12 cm over the floor).
        config["regions"]["exception_tray"] = {"min": [round(tx - ix/2, 4), round(ty - iy/2, 4), round(floor - .002, 4)],
                                               "max": [round(tx + ix/2, 4), round(ty + iy/2, 4), round(floor + TRAY_REGION_TOP, 4)]}
        # The tray floor as a support surface (supported_by: touching its collision geom, centre above it).
        config["regions"]["tray_floor"] = {"min": [round(tx - ix/2, 4), round(ty - iy/2, 4), round(floor - .02, 4)],
                                           "max": [round(tx + ix/2, 4), round(ty + iy/2, 4), round(floor, 4)]}
        config["surfaces"]["tray_floor"] = "tray_floor"
        config["induct"].update(jam=JAM, tray_centre_m=list(TRAY_XY), tray_floor_m=round(floor, 4),
                                tray_wall_top_m=round(table_top + tray["dimensions_m"][2], 4))
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(out / "scene.xml", encoding="utf-8", xml_declaration=True)
    note = "# Generated by build.py.\n" if variant == "base" else f"# Generated by build.py (variant: {variant}).\n"
    (out / "layout.yaml").write_text(note + yaml.safe_dump(config, sort_keys=False, default_flow_style=None),
                                     encoding="utf-8")


if __name__ == "__main__":
    for name in VARIANTS:
        build(name)
