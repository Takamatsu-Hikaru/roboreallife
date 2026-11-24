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


def build():
    lib = AssetLibrary(root=BOLTS)
    scene = ET.Element("mujoco", model="bolt_sort_v0")
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    workshop(world, assets)
    objects = []

    def place(asset, name, pos, *, dynamic=False, yaw=0):
        lib.place(scene, asset, name, pos, dynamic=dynamic, yaw=yaw, file_base=HERE)
        if dynamic:
            objects.append(dict(name=name, half_extents=(np.array(lib.meta(asset)["dimensions_m"]) / 2).round(5).tolist()))

    top = lib.meta("workbench")["top_height_m"]
    place("workbench", "bench", (*BENCH, 0))
    place("part_tray", "tray", (*TRAY, top))
    floor = top + lib.meta("part_tray")["floor_height_m"]
    for sku, y in zip(ITEMS, SLOTS_Y):
        place(sku, sku, (SLOT_X, y, floor + lib.meta(sku)["dimensions_m"][2] / 2 + .0005), dynamic=True)
    for key, y in BINS.items():
        place(key, key, (BIN_X, y, top))
    illumination(world)
    overview(world)

    cav = lib.meta(TARGET_BIN)["cavity_m"]
    by = BINS[TARGET_BIN]
    wall = (lib.meta(TARGET_BIN)["dimensions_m"][2] - cav[2])          # floor thickness
    config = dict(
        initial_joints={"leg_joint1": .30, "leg_joint2": .60, "leg_joint3": .30, "head_joint1": -.65, "head_joint2": .35,
                        **TUCKED_RIGHT},
        cameras={"head": {"mount": {"fovy": 68}}},
        layout={"objects": ITEMS, "slots": [[SLOT_X, y, floor] for y in SLOTS_Y], "yaw_deg": 30},
        regions={
            "bin_floor": {"min": [round(BIN_X - cav[0]/2, 4), round(by - cav[1]/2, 4), round(top, 4)],
                          "max": [round(BIN_X + cav[0]/2, 4), round(by + cav[1]/2, 4), round(top + wall, 4)]},
            # Inside the bin's footprint and above its floor. The top is 0.10 m above the rim: a 92 mm
            # bolt standing in the 100 mm bin reaches the rim and still counts as sorted.
            "bin_cavity": {"min": [round(BIN_X - cav[0]/2, 4), round(by - cav[1]/2, 4), round(top + wall - .002, 4)],
                           "max": [round(BIN_X + cav[0]/2, 4), round(by + cav[1]/2, 4), round(top + .20, 4)]},
        },
        surfaces={"bin_floor": f"{TARGET_BIN}_floor"},
        objects=objects,
        sort={"arm": "right", "bins_y_m": BINS, "bin_x_m": BIN_X, "bin_rim_z_m": round(top + .10, 4),
              "tray_rim_z_m": round(top + lib.meta("part_tray")["dimensions_m"][2], 4), "aisle_x_m": .50},
    )
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(HERE / "scene.xml", encoding="utf-8", xml_declaration=True)
    (HERE / "layout.yaml").write_text("# Generated by build.py.\n" + yaml.safe_dump(config, sort_keys=False, default_flow_style=None),
                                      encoding="utf-8")


if __name__ == "__main__":
    build()
