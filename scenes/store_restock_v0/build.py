"""Walk-in cooler stocking aisle. Regenerate with python -m scenes.store_restock_v0.build.

Coordinates in metres. Galbot faces +X from the stocking aisle; the lanes run along +X toward the
store-side glass doors, so a bottle pushed in at the back ends up behind the bottles customers see.
Lanes are numbered 1-6 from the robot's left (+Y) to its right (-Y), as printed on the lane tags.
"""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml
from PIL import Image, ImageDraw

from rrl.assets.library import AssetLibrary
from scenes.pharmacy_v0.shopfit import box, graphic, numbers

HERE = Path(__file__).resolve().parent
STORE = Path(__file__).resolve().parents[2] / "assets" / "store"
RACK_X, RACK_Y = .64, -.22          # stocking-side edge and centre of the rack
WORK_LEVEL = 1                       # deck at z = 0.70, level with the cart tray
TARGET, TARGET_LANE = "drink_01", 3
CART = (.38, -.84)
TRAY_ITEMS = ["drink_01", "drink_02", "drink_04"]
# Staggered so the bottles do not hide each other from the head camera.
TRAY_SLOTS = [(.33, -.62), (.43, -.74), (.33, -.86)]   # rear grasp passes between the front two; clear of the upper arm at the lanes
# Bottles already in each work-level lane, packed against the door-side stop.
LANE_STOCK = {1: ("drink_03", 5), 2: ("drink_02", 4), 3: ("drink_01", 2), 4: ("drink_04", 5),
              5: ("drink_05", 4), 6: ("drink_06", 5)}
PITCH = .067                          # bottle-to-bottle spacing in a lane
TRAY_YAW = -70                        # labels turned toward the head camera (degrees)

# The default ready pose is kept for this scene: tucked poses change the IK branch of every later
# reference action (path_check: joint jumps, unreachable points). Known issue, report-only (D19): with
# the target in the front-right cart slot (4 of 10 states) the right hand hides it from the head camera.

def font(size, bold=False):
    import os
    from PIL import ImageFont
    return ImageFont.truetype(os.environ["RRL_FONT_BOLD" if bold else "RRL_FONT"], size)


def lane_tag(number):
    img = Image.new("RGB", (256, 96), "#f4c430")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 255, 95), outline="#2b2b2b", width=6)
    d.text((128, 50), f"货道 {number}", font=font(52, True), fill="#1b1b1b", anchor="mm")
    img.save(HERE / f"lane_{number}.png")


def cold_room(world, assets):
    for name, rgb, rough, metal, extra in (
        ("panel", (.93, .94, .95), .55, .05, {}), ("floor_epoxy", (.42, .45, .47), .62, .0, {}),
        ("kick", (.62, .65, .67), .35, .6, {}), ("door_glow", (1., .98, .92), .9, 0., {"emission": "1.6"}),
        ("door_frame", (.16, .17, .18), .4, .5, {}), ("lamp", (1., 1., 1.), .9, 0., {"emission": "2.5"}),
    ):
        ET.SubElement(assets, "material", name=name, rgba=numbers((*rgb, 1)), roughness=str(rough),
                      metallic=str(metal), **extra)
    box(world, "room_floor", (0, 0, -.008), (3.5, 3.5, .01), "floor_epoxy", collision=True)
    # Insulated panel walls of the aisle (left, right, behind the robot) with steel kick plates.
    for name, pos, half in (("room_wall_left", (.2, 1.15, 1.3), (1.6, .05, 1.3)),
                            ("room_wall_right", (.2, -1.45, 1.3), (1.6, .05, 1.3)),
                            ("room_wall_back", (-1.3, -.15, 1.3), (.05, 1.4, 1.3))):
        box(world, name, pos, half, "panel")
        box(world, name + "_kick", (pos[0], pos[1], .1), (half[0] + .003, half[1] + .003, .1), "kick")
    box(world, "room_ceiling", (.2, -.15, 2.62), (1.6, 1.4, .02), "panel")
    # Store-side glass doors behind the rack: bright retail light leaks through between the bottles.
    box(world, "room_doors_glow", (RACK_X + .62, RACK_Y, 1.0), (.01, .75, .95), "door_glow")
    for i, y in enumerate(np.linspace(RACK_Y - .74, RACK_Y + .74, 4)):
        box(world, f"room_door_mullion_{i}", (RACK_X + .60, y, 1.0), (.02, .02, .95), "door_frame")
    for i, y in enumerate((-.75, .35)):
        box(world, f"room_strip_lamp_{i}", (.1, y, 2.59), (.6, .03, .01), "lamp")


def illumination(world):
    # Cold, even LED light from strip lamps; a warm key from the store doors.
    ET.SubElement(world, "light", name="aisle_key", pos="-.6 -.5 2.5", dir=".72 .1 -.69", type="directional",
                  diffuse=".70 .74 .80", intensity="150000", specular=".18 .18 .2", castshadow="true")
    ET.SubElement(world, "light", name="aisle_fill", pos="-.3 1.0 2.4", dir=".5 -.45 -.74", type="directional",
                  diffuse=".34 .36 .40", intensity="70000", specular=".05 .05 .06", castshadow="false")
    ET.SubElement(world, "light", name="door_back", pos=f"{RACK_X + .55} {RACK_Y} 1.2", dir="-1 0 -.15",
                  type="spot", diffuse="1 .95 .85", intensity="9000", cutoff="70", castshadow="false")


def overview(world):
    eye, look = np.array([-.55, -1.30, 1.75]), np.array([.55, -.35, .85])
    forward = look - eye
    right = np.cross(forward, [0, 0, 1]); right /= np.linalg.norm(right)
    up = np.cross(right, forward); up /= np.linalg.norm(up)
    ET.SubElement(world, "camera", name="overview", pos=numbers(eye), xyaxes=numbers((*right, *up)), fovy="50")


def lane_y(number, centres):
    # Lane 1 is the robot's leftmost (+Y) lane.
    return round(RACK_Y + sorted(centres, reverse=True)[number - 1], 4)


def build():
    lib = AssetLibrary(root=STORE)
    scene = ET.Element("mujoco", model="store_restock_v0")
    # Half-kilogram bottles creep through the fingers under MuJoCo's default soft contacts (the
    # model's gripper force is capped at 5). Elliptic cones, a higher friction impedance ratio and
    # the noslip post-solver hold them, as MuJoCo recommends for grasping.
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    cold_room(world, assets)
    objects = []

    def place(asset, name, pos, *, dynamic=False, yaw=0):
        body = lib.place(scene, asset, name, pos, dynamic=dynamic, yaw=yaw, file_base=HERE)
        if dynamic:
            row = dict(name=name, half_extents=(np.array(lib.meta(asset)["dimensions_m"]) / 2).round(5).tolist())
            if asset.startswith("drink_"):
                row["shape"] = "cylinder"            # bottles: the judge uses the true round envelope
            objects.append(row)
        return body

    rack = lib.meta("cooler_rack")
    levels, centres = rack["shelf_surface_heights_m"], rack["lane_centres_y_m"]
    depth = rack["dimensions_m"][0]
    place("cooler_rack", "rack", (RACK_X, RACK_Y, 0))
    half_h = lib.meta(TARGET)["dimensions_m"][2] / 2
    front = RACK_X + depth - .014 - .0325          # first bottle centre against the door-side stop
    for level, top in enumerate(levels):
        for number in range(1, 7):
            y = lane_y(number, centres)
            if level == WORK_LEVEL:
                sku, count = LANE_STOCK[number]
            else:
                sku, count = f"drink_{(number + 2*level) % 6 + 1:02d}", 3 + (number + level) % 4
            for k in range(count):
                name = f"lane{number}_{level}_{k}"
                # Only the work level is dynamic; the rest is fixed set dressing.
                place(sku, name, (round(front - k * PITCH, 4), y, top + half_h + .0005),
                      dynamic=(level == WORK_LEVEL), yaw=(k * 37 + number * 11) % 9 - 4)
    for number in range(1, 7):
        lane_tag(number)
        graphic(world, assets, f"lane_tag_{number}", (RACK_X - .004, lane_y(number, centres), levels[WORK_LEVEL] - .03),
                .07, .026, f"lane_{number}.png")

    cart_top = lib.meta("stock_cart")["top_height_m"]
    place("stock_cart", "cart", (*CART, 0))
    for sku, (x, y) in zip(TRAY_ITEMS, TRAY_SLOTS):
        place(sku, sku, (x, y, cart_top + half_h + .0005), dynamic=True, yaw=TRAY_YAW)
    illumination(world)
    overview(world)

    top = levels[WORK_LEVEL]
    ly = lane_y(TARGET_LANE, centres)
    w = rack["lane_width_m"] / 2 - .002
    last_stock = front - (LANE_STOCK[TARGET_LANE][1] - 1) * PITCH
    back_limit = last_stock - .0325 - .002     # the slot behind the last bottle already in the lane
    config = dict(
        initial_joints={"leg_joint1": .30, "leg_joint2": .60, "leg_joint3": .30, "head_joint1": -.85, "head_joint2": .25},
        cameras={"head": {"mount": {"fovy": 68}}},
        layout={"objects": TRAY_ITEMS, "slots": [[x, y, cart_top] for x, y in TRAY_SLOTS], "yaw_deg": 8},
        regions={
            "lane_floor": {"min": [RACK_X + .005, round(ly - w, 4), top - .012], "max": [round(back_limit, 4), round(ly + w, 4), top]},
            "lane_slot": {"min": [RACK_X - .002, round(ly - w, 4), top - .002], "max": [round(back_limit, 4), round(ly + w, 4), round(top + .215, 4)]},
        },
        surfaces={"lane_floor": f"rack_deck_{WORK_LEVEL}"},
        objects=objects,
        restock={"arm": "right", "target_lane": TARGET_LANE, "lane_y_m": ly, "deck_z_m": top,
                 "divider_top_m": round(top + rack["divider_height_m"], 4),
                 "insert_x_m": round(RACK_X + .075, 4), "aisle_x_m": round(RACK_X - .05, 4),
                 "pregrasp_offset_m": .09, "lane_centres_world_y_m": [lane_y(n, centres) for n in range(1, 7)]},
    )
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(HERE / "scene.xml", encoding="utf-8", xml_declaration=True)
    (HERE / "layout.yaml").write_text("# Generated by build.py; lane 1 is the robot's leftmost lane.\n"
                                      + yaml.safe_dump(config, sort_keys=False, default_flow_style=None),
                                      encoding="utf-8")


if __name__ == "__main__":
    build()
