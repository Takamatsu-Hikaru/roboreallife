"""Parcel induction station at a sorting centre. Regenerate with python -m scenes.parcel_induct_v0.build.

Coordinates in metres. Galbot faces +X. A belt conveyor runs along +Y in front of it, with a yellow
induction frame painted on the belt; a scanner arch stands downstream. Parcels arrive on an infeed
table to the robot's right. Layout distances reuse what the store scene proved reachable.
"""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml

from rrl.assets.library import AssetLibrary
from scenes.pharmacy_v0.shopfit import box, numbers

HERE = Path(__file__).resolve().parent
PARCEL = Path(__file__).resolve().parents[2] / "assets" / "parcel"
BELT_X, BELT_Y = .77, -.17          # belt centre; its near edge is at x = 0.56
TABLE = (.31, -.70)        # x edge 0.51 clears the conveyor; inner y edge -0.50 clears the elbow
TARGET = "parcel_01"
ITEMS = ["parcel_01", "parcel_02"]          # target and its look-alike (tail 4471)
SLOTS_Y = [-.61, -.77]           # 160 mm pitch: the open fingers keep ~2 cm from the neighbour
ZONE = {"x": (.64, .96), "y": (-.33, -.01)}     # induction frame painted on the belt

# Right arm raised and drawn in (TCP at 0.38, -0.30, 1.18 m, solved by tools/arm_pose.py) so the
# head camera sees the work surface instead of the default ready pose's forearm.
TUCKED_RIGHT = {"right_arm_joint1": .3935, "right_arm_joint2": -1.4879, "right_arm_joint3": .1439, "right_arm_joint4": 2.4436,
                        "right_arm_joint5": 2.6955, "right_arm_joint6": -.5051, "right_arm_joint7": -.2}

def hall(world, assets):
    for name, rgb, rough, metal, extra in (
        ("concrete", (.55, .56, .55), .85, 0, {}), ("hall_wall", (.86, .87, .85), .7, 0, {}),
        ("safety", (.96, .80, .08), .6, 0, {}), ("arch", (.22, .45, .80), .45, .3, {}),
        ("arch_dark", (.12, .13, .14), .5, .3, {}), ("beacon", (.2, 1., .3), .5, 0, {"emission": "2"}),
        ("lamp", (1., 1., 1.), .9, 0., {"emission": "2.5"}),
    ):
        ET.SubElement(assets, "material", name=name, rgba=numbers((*rgb, 1)), roughness=str(rough),
                      metallic=str(metal), **extra)
    box(world, "hall_floor", (0, 0, -.008), (4, 4, .01), "concrete", collision=True)
    # Painted walkway lines on the floor beside the conveyor.
    for i, x in enumerate((.50, 1.04)):
        box(world, f"hall_floor_line_{i}", (x, BELT_Y, .0025), (.025, 1.6, .0005), "safety")
    box(world, "hall_wall_back", (-1.6, 0, 1.6), (.05, 3, 1.6), "hall_wall")
    box(world, "hall_wall_far", (2.6, 0, 1.6), (.05, 3, 1.6), "hall_wall")
    box(world, "hall_wall_right", (.5, -2.2, 1.6), (2.1, .05, 1.6), "hall_wall")
    box(world, "hall_wall_left", (.5, 1.7, 1.6), (2.1, .05, 1.6), "hall_wall")
    # Scanner arch downstream of the induction frame (+Y).
    y = BELT_Y + .55
    for i, x in enumerate((BELT_X - .27, BELT_X + .27)):
        box(world, f"hall_arch_post_{i}", (x, y, .62), (.03, .05, .62), "arch")
    box(world, "hall_arch_beam", (BELT_X, y, 1.24), (.30, .06, .05), "arch")
    box(world, "hall_arch_scanner", (BELT_X, y, 1.17), (.20, .04, .02), "arch_dark")
    box(world, "hall_arch_beacon", (BELT_X + .25, y, 1.31), (.02, .02, .02), "beacon")
    for i, y in enumerate((-1.0, .4)):
        box(world, f"hall_lamp_{i}", (.6, y, 3.0), (.8, .05, .01), "lamp")


def induction_frame(world, assets, top):
    # Yellow tape frame on the belt: four thin, purely visual strips.
    (x0, x1), (y0, y1) = ZONE["x"], ZONE["y"]
    t, z = .012, top + .0006
    for name, pos, half in (("n", ((x0+x1)/2, y1, z), ((x1-x0)/2, t, .0005)), ("s", ((x0+x1)/2, y0, z), ((x1-x0)/2, t, .0005)),
                            ("w", (x0, (y0+y1)/2, z), (t, (y1-y0)/2, .0005)), ("e", (x1, (y0+y1)/2, z), (t, (y1-y0)/2, .0005))):
        ET.SubElement(world, "geom", name=f"zone_{name}", type="box", pos=numbers(pos), size=numbers(half),
                      material="safety", contype="0", conaffinity="0")


def illumination(world):
    ET.SubElement(world, "light", name="hall_key", pos="-.5 -.8 2.8", dir=".55 .25 -.8", type="directional",
                  diffuse=".78 .78 .76", intensity="160000", specular=".2 .2 .2", castshadow="true")
    ET.SubElement(world, "light", name="hall_fill", pos="-.3 1.2 2.6", dir=".45 -.5 -.74", type="directional",
                  diffuse=".36 .37 .40", intensity="80000", specular=".05 .05 .06", castshadow="false")


def overview(world):
    eye, look = np.array([-.55, -1.35, 1.80]), np.array([.62, -.38, .78])
    forward = look - eye
    right = np.cross(forward, [0, 0, 1]); right /= np.linalg.norm(right)
    up = np.cross(right, forward); up /= np.linalg.norm(up)
    ET.SubElement(world, "camera", name="overview", pos=numbers(eye), xyaxes=numbers((*right, *up)), fovy="52")


def build():
    lib = AssetLibrary(root=PARCEL)
    scene = ET.Element("mujoco", model="parcel_induct_v0")
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    hall(world, assets)
    objects = []

    def place(asset, name, pos, *, dynamic=False, yaw=0):
        lib.place(scene, asset, name, pos, dynamic=dynamic, yaw=yaw, file_base=HERE)
        if dynamic:
            objects.append(dict(name=name, half_extents=(np.array(lib.meta(asset)["dimensions_m"]) / 2).round(5).tolist()))

    conveyor = lib.meta("conveyor")
    top = conveyor["belt_top_m"]
    place("conveyor", "conveyor", (BELT_X, BELT_Y, 0))
    induction_frame(world, assets, top)
    # Parcels already travelling on the belt, outside the frame, add realism and a disturbance check.
    for i, (sku, y) in enumerate((("parcel_04", BELT_Y + .40), ("parcel_05", BELT_Y - .52), ("parcel_03", BELT_Y + .72))):
        half_z = lib.meta(sku)["dimensions_m"][2] / 2
        place(sku, f"belt_{i}", (BELT_X + .03 * (-1) ** i, y, top + half_z + .0005), dynamic=True, yaw=10 - 25 * i)
    table_top = lib.meta("infeed_table")["top_height_m"]
    place("infeed_table", "table", (*TABLE, 0))
    for sku, y in zip(ITEMS, SLOTS_Y):
        half_z = lib.meta(sku)["dimensions_m"][2] / 2
        place(sku, sku, (TABLE[0] + .03, y, table_top + half_z + .0005), dynamic=True)
    illumination(world)
    overview(world)

    (x0, x1), (y0, y1) = ZONE["x"], ZONE["y"]
    config = dict(
        initial_joints={"leg_joint1": .30, "leg_joint2": .60, "leg_joint3": .30, "head_joint1": -.85, "head_joint2": .25,
                        **TUCKED_RIGHT},
        cameras={"head": {"mount": {"fovy": 68}}},
        layout={"objects": ITEMS, "slots": [[TABLE[0] + .03, y, table_top] for y in SLOTS_Y], "yaw_deg": 6},
        regions={
            "belt_surface": {"min": [round(BELT_X - conveyor["belt_width_m"]/2, 4), round(BELT_Y - conveyor["belt_length_m"]/2, 4), round(top - .02, 4)],
                             "max": [round(BELT_X + conveyor["belt_width_m"]/2, 4), round(BELT_Y + conveyor["belt_length_m"]/2, 4), top]},
            "induction_frame": {"min": [x0, y0, round(top - .002, 4)], "max": [x1, y1, round(top + .25, 4)]},
        },
        surfaces={"belt_surface": "conveyor_belt"},
        objects=objects,
        induct={"arm": "right", "zone_centre_m": [round((x0+x1)/2, 4), round((y0+y1)/2, 4)], "belt_top_m": top,
                "guard_top_m": round(top + .07, 4), "aisle_x_m": .57,
                "table_stock_top_m": round(table_top + max(lib.meta(k)["dimensions_m"][2] for k in ITEMS), 4)},
    )
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(HERE / "scene.xml", encoding="utf-8", xml_declaration=True)
    (HERE / "layout.yaml").write_text("# Generated by build.py.\n" + yaml.safe_dump(config, sort_keys=False, default_flow_style=None),
                                      encoding="utf-8")


if __name__ == "__main__":
    build()
