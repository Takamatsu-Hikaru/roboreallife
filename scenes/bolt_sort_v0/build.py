"""Wind-turbine bolt sorting at a fitter's bench. Regenerate with python -m scenes.bolt_sort_v0.build.

Coordinates in metres; Galbot faces +X. Bolts stand head-down in a foam tray on the right of the
bench; three open sorting bins labelled M16 / M20 / M24 stand on the left, labels facing the robot.
"""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml

from rrl.assets.library import AssetLibrary
from scenes.pharmacy_v0.shopfit import box, numbers

HERE = Path(__file__).resolve().parent
BOLTS = Path(__file__).resolve().parents[2] / "assets" / "bolts"
BENCH = (.78, -.33)
TRAY = (.62, -.60)
ITEMS = ["bolt_m20", "bolt_m16", "bolt_m24"]
SLOTS_Y = [-.49, -.59, -.69]          # one row across the tray, 100 mm pitch
SLOT_X = .58
BINS = {"bin_m16": .00, "bin_m20": -.17, "bin_m24": -.34}
BIN_X = .72
TARGET, TARGET_BIN = "bolt_m20", "bin_m20"
# Variants for the harder tasks (each writes scenes/bolt_sort_v0/<variant>/; "base" is the L1 scene).
#   length (L2):    M20x60 and M20x80 (same thread and finish) plus an M16 in the tray; bins M16 / M20x60 / M20x80.
#   multi (L3):     the L1 bench; every bin gets its own regions (three bolts, three bins).
#   misplaced (L4): no part tray; the M16 bin is a shallow tray-bin holding three M16 and one stray M20
#                   (front row, left or right), which goes to the M20 bin. The M16 stay where they are.
#                   Bins M24 / M20 / M16 from the left: the right hand reaches into the bin next to the
#                   tray with a level grip; at the far-left bin it could not (sequential IK fails).
# tray: [(instance, asset)] in slot order; bins: {instance: (asset, y)}.
VARIANTS = {
    "base": dict(tray=[(k, k) for k in ITEMS], bins={k: (k, y) for k, y in BINS.items()}),
    # length / multi: a tray with a 15 mm lip on the robot side. Gripped at 60% of its height a short bolt
    # (M16x60, M20x60) puts the gripper base 6 mm into the 40 mm wall; gripped near the tip instead it
    # swung and slipped out on the way (bolt_length_v0 a1: 2/10); standing 7 cm deeper in the tray, the
    # wrist hit the wall instead (tools/path_check).
    "length": dict(tray_asset="part_tray_low", tray=[("bolt_m20x60", "bolt_m20x60"), ("bolt_m20x80", "bolt_m20"), ("bolt_m16", "bolt_m16")],
                   bins={"bin_m16": ("bin_m16", .00), "bin_m20x60": ("bin_m20x60", -.17),
                         "bin_m20x80": ("bin_m20x80", -.34)}),
    "multi": dict(tray_asset="part_tray_low", tray=[(k, k) for k in ITEMS], bins={k: (k, y) for k, y in BINS.items()}),
    # No part tray: the wrist passes over its corner when the hand reaches the right front place of the
    # M16 bin (tools/path_check: 7 mm into its wall), and there is nothing to take from it here.
    "misplaced": dict(tray=None, bins={"bin_m24": ("bin_m24", .00), "bin_m20": ("bin_m20", -.17),
                                                         "bin_m16": ("bin_m16_shallow", -.34)}),
}
TRAY_STATES = [f"tray_{i:02d}" for i in range(1, 11)]
BIN_STATES = [f"bin_{i:02d}" for i in range(1, 11)]
STRAY_ASSETS = {"bolt_m20": "bolt_m20", "bolt_m16_a": "bolt_m16", "bolt_m16_b": "bolt_m16", "bolt_m16_c": "bolt_m16"}


def stray_layout(state_index, cx, cy):
    """Misplaced variant: (x, y, yaw deg) of each bolt standing in the M16 bin. Front row: the M20 on the
    left (even states) or the right, one M16 in the other front place 75 mm away; two M16 in the back
    row 60 mm behind. The left front place is only 30 mm off centre: an open hand there keeps clear of the
    tall M20 bin next door. Small seeded jitter on every pose."""
    rng = np.random.default_rng(1000 + state_index)
    left, right = cy + .03, cy - .045
    m20, m16 = (left, right) if state_index % 2 == 0 else (right, left)
    nominal = {"bolt_m20": (cx - .03, m20), "bolt_m16_a": (cx - .03, m16),
               "bolt_m16_b": (cx + .03, cy - .04), "bolt_m16_c": (cx + .03, cy + .04)}
    return {k: (x + rng.uniform(-.005, .005), y + rng.uniform(-.004, .004), rng.uniform(-15, 15))
            for k, (x, y) in nominal.items()}


# Right arm raised and drawn in (solved by tools/arm_pose.py) so the head camera sees the bench.
TUCKED_RIGHT = {"right_arm_joint1": .3935, "right_arm_joint2": -1.4879, "right_arm_joint3": .1439, "right_arm_joint4": 2.4436,
                "right_arm_joint5": 2.6955, "right_arm_joint6": -.5051, "right_arm_joint7": -.2}


def workshop(world, assets):
    for name, rgb, rough, metal, extra in (
        ("epoxy_green", (.30, .42, .36), .55, 0, {}), ("wall_paint", (.82, .83, .80), .75, 0, {}),
        ("pegboard", (.55, .45, .33), .8, 0, {}), ("tool_red", (.75, .12, .10), .5, .2, {}),
        ("lamp", (1., 1., 1.), .9, 0., {"emission": "2.5"}),
    ):
        ET.SubElement(assets, "material", name=name, rgba=numbers((*rgb, 1)), roughness=str(rough),
                      metallic=str(metal), **extra)
    box(world, "shop_floor", (0, 0, -.008), (4, 4, .01), "epoxy_green", collision=True)
    box(world, "shop_wall_far", (1.35, -.3, 1.5), (.05, 2.5, 1.5), "wall_paint")
    box(world, "shop_wall_left", (0, 1.6, 1.5), (2.5, .05, 1.5), "wall_paint")
    box(world, "shop_wall_right", (0, -2.0, 1.5), (2.5, .05, 1.5), "wall_paint")
    box(world, "shop_wall_back", (-1.5, -.2, 1.5), (.05, 2.2, 1.5), "wall_paint")
    # Pegboard with a few tools behind the bench, for a real workshop look (visual only).
    box(world, "shop_pegboard", (1.29, BENCH[1], 1.25), (.01, .55, .35), "pegboard")
    for i, (y, z, h) in enumerate(((-.60, 1.30, .10), (-.40, 1.22, .14), (-.15, 1.32, .08), (.05, 1.20, .12))):
        box(world, f"shop_tool_{i}", (1.27, BENCH[1] + y + .3, z), (.012, .015, h), "tool_red")
    for i, y in enumerate((-.9, .3)):
        box(world, f"shop_lamp_{i}", (.6, y, 2.6), (.7, .04, .01), "lamp")


def illumination(world):
    ET.SubElement(world, "light", name="shop_key", pos="-.5 -.9 2.6", dir=".55 .3 -.78", type="directional",
                  diffuse=".80 .79 .76", intensity="155000", specular=".22 .22 .22", castshadow="true")
    ET.SubElement(world, "light", name="shop_fill", pos="-.3 1.1 2.4", dir=".45 -.5 -.74", type="directional",
                  diffuse=".36 .37 .40", intensity="80000", specular=".05 .05 .06", castshadow="false")


def overview(world):
    eye, look = np.array([-.50, -1.30, 1.75]), np.array([.66, -.36, .80])
    forward = look - eye
    right = np.cross(forward, [0, 0, 1]); right /= np.linalg.norm(right)
    up = np.cross(right, forward); up /= np.linalg.norm(up)
    ET.SubElement(world, "camera", name="overview", pos=numbers(eye), xyaxes=numbers((*right, *up)), fovy="50")


def build(variant="base"):
    spec = VARIANTS[variant]
    out = HERE if variant == "base" else HERE / variant
    out.mkdir(exist_ok=True)
    lib = AssetLibrary(root=BOLTS)
    scene = ET.Element("mujoco", model="bolt_sort_v0" if variant == "base" else f"bolt_sort_v0_{variant}")
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    workshop(world, assets)
    objects = []

    def place(asset, name, pos, *, dynamic=False, yaw=0):
        lib.place(scene, asset, name, pos, dynamic=dynamic, yaw=yaw, file_base=out)
        if dynamic:
            objects.append(dict(name=name, half_extents=(np.array(lib.meta(asset)["dimensions_m"]) / 2).round(5).tolist()))

    top = lib.meta("workbench")["top_height_m"]
    place("workbench", "bench", (*BENCH, 0))
    if spec["tray"] is not None:
        place(spec.get("tray_asset", "part_tray"), "tray", (*TRAY, top))
    floor = top + lib.meta("part_tray")["floor_height_m"]
    slot_x = spec.get("slot_x", SLOT_X)
    for (name, sku), y in zip(spec["tray"] or [], SLOTS_Y):
        place(sku, name, (slot_x, y, floor + lib.meta(sku)["dimensions_m"][2] / 2 + .0005), dynamic=True)
    for name, (key, y) in spec["bins"].items():
        place(key, name, (BIN_X, y, top))
    states = {}
    if variant == "misplaced":
        shallow = lib.meta("bin_m16_shallow")
        bin_floor = top + shallow["dimensions_m"][2] - shallow["cavity_m"][2]
        for i, state in enumerate(BIN_STATES):
            states[state] = {}
            for name, (x, y, yaw) in stray_layout(i, BIN_X, spec["bins"]["bin_m16"][1]).items():
                z = bin_floor + lib.meta(STRAY_ASSETS[name])["dimensions_m"][2] / 2 + .0005
                half = np.radians(yaw) / 2
                states[state][name] = [round(float(x), 5), round(float(y), 5), round(float(z), 5),
                                       float(np.cos(half)), 0., 0., float(np.sin(half))]
        for name, pose in states[BIN_STATES[0]].items():
            place(STRAY_ASSETS[name], name, tuple(pose[:3]), dynamic=True)
    illumination(world)
    overview(world)

    def bin_regions(name):
        key, by = spec["bins"][name]
        cav = lib.meta(key)["cavity_m"]
        wall = (lib.meta(key)["dimensions_m"][2] - cav[2])          # floor thickness
        floor_box = {"min": [round(BIN_X - cav[0]/2, 4), round(by - cav[1]/2, 4), round(top, 4)],
                     "max": [round(BIN_X + cav[0]/2, 4), round(by + cav[1]/2, 4), round(top + wall, 4)]}
        # Inside the bin's footprint and above its floor. The top is 0.10 m above the rim: a 92 mm
        # bolt standing in the 100 mm bin reaches the rim and still counts as sorted.
        cavity = {"min": [round(BIN_X - cav[0]/2, 4), round(by - cav[1]/2, 4), round(top + wall - .002, 4)],
                  "max": [round(BIN_X + cav[0]/2, 4), round(by + cav[1]/2, 4), round(top + .20, 4)]}
        return floor_box, cavity

    if variant == "base":
        floor_box, cavity = bin_regions(TARGET_BIN)
        regions = {"bin_floor": floor_box, "bin_cavity": cavity}
        surfaces = {"bin_floor": f"{TARGET_BIN}_floor"}
    else:
        # Every bin: <bin>_floor (support slab, also the support surface name) and <bin>_cavity.
        regions, surfaces = {}, {}
        for name in spec["bins"]:
            regions[f"{name}_floor"], regions[f"{name}_cavity"] = bin_regions(name)
            surfaces[f"{name}_floor"] = f"{name}_floor"
    if variant == "misplaced":
        layout = {"objects": [], "slots": [], "yaw_deg": 0, "states": states}
    else:
        layout = {"objects": [name for name, _ in spec["tray"]], "slots": [[slot_x, y, floor] for y in SLOTS_Y],
                  "yaw_deg": 30}
    sort = {"arm": "right", "bins_y_m": {k: y for k, (_, y) in spec["bins"].items()}, "bin_x_m": BIN_X,
            "bin_rim_z_m": round(top + .10, 4),
            "tray_rim_z_m": round(top + lib.meta("part_tray")["dimensions_m"][2], 4), "aisle_x_m": .50}
    if variant == "misplaced":
        sort["shallow_rim_z_m"] = round(top + lib.meta("bin_m16_shallow")["dimensions_m"][2], 4)
    config = dict(
        initial_joints={"leg_joint1": .30, "leg_joint2": .60, "leg_joint3": .30, "head_joint1": -.65, "head_joint2": .35,
                        **TUCKED_RIGHT},
        cameras={"head": {"mount": {"fovy": 68}}},
        layout=layout,
        regions=regions,
        surfaces=surfaces,
        objects=objects,
        sort=sort,
    )
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(out / "scene.xml", encoding="utf-8", xml_declaration=True)
    (out / "layout.yaml").write_text("# Generated by build.py.\n" + yaml.safe_dump(config, sort_keys=False, default_flow_style=None),
                                     encoding="utf-8")


if __name__ == "__main__":
    for name in VARIANTS:
        build(name)
