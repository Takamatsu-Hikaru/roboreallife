"""Build a compact domestic kitchen for the breakfast-counter demo."""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageEnhance
import yaml

from assets.build.common import Mesh, nums

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TOP = .90
PAD_TOP = .911
CUP_RADIUS = .024
CUP_HEIGHT = .092
PICK = (.49, .055)
PLACE = (.66, -.10)


def box(parent, name, pos, size, material, *, collision=False, quat=None):
    geom = ET.SubElement(parent, "geom", name=name, type="box", pos=nums(pos), size=nums(size),
                         material=material, contype=str(int(collision)), conaffinity=str(int(collision)))
    if quat is not None:
        geom.set("quat", nums(quat))


def cylinder(parent, name, pos, radius, half, material, *, axis=(0, 0, 1)):
    start = np.asarray(pos) - np.asarray(axis) * half
    end = np.asarray(pos) + np.asarray(axis) * half
    ET.SubElement(parent, "geom", name=name, type="cylinder", size=nums((radius,)),
                  fromto=nums((*start, *end)), material=material, contype="0", conaffinity="0")


def mesh_geom(asset, body, name, mesh, material, pos=(0, 0, 0)):
    mesh.save(HERE / f"{name}.obj")
    ET.SubElement(asset, "mesh", name=name, file=f"{name}.obj")
    ET.SubElement(body, "geom", name=name, type="mesh", mesh=name, pos=nums(pos),
                  material=material, contype="0", conaffinity="0", density="0")


def material(asset, name, color, roughness, metallic=0, emission=0, *, maps=None, repeat=1):
    mat = ET.Element("material", name=name, rgba=nums((*color, 1)), roughness=str(roughness),
                     metallic=str(metallic), emission=str(emission),
                     texrepeat=nums((repeat, repeat)), texuniform="true")
    for role, image in (maps or {}).items():
        tag = f"{name}_{role}"
        path = HERE / f"{tag}.png"
        image.save(path, optimize=True)
        ET.SubElement(asset, "texture", name=tag, type="2d", file=path.name)
        ET.SubElement(mat, "layer", role=role, texture=tag)
    asset.append(mat)


def finishes(asset):
    oak = REPO / "assets/third_party/polyhaven_wood_floor"
    color = Image.open(oak / "color.jpg").convert("RGB")
    normal = Image.open(oak / "normalgl.jpg").convert("RGB")
    rough = Image.open(oak / "roughness.jpg").convert("RGB").point(lambda value: 126 + .39*value)
    material(asset, "oak_floor", (1, .98, .92), .65, repeat=.59, maps={
        "rgb": ImageEnhance.Color(color).enhance(.71),
        "normal": Image.blend(normal, Image.new("RGB", normal.size, (128, 128, 255)), .61),
        "roughness": rough,
    })
    rng = np.random.default_rng(411)
    texture = np.tile(np.array([216., 212., 200.]), (512, 512, 1))
    texture += rng.normal(0, 1.8, (512, 512, 1))
    grits = rng.integers(0, 512, (2150, 2))
    texture[grits[:, 0], grits[:, 1]] -= rng.uniform(8, 28, (2150, 1))
    material(asset, "quartz", (1, .98, .96), .68, repeat=2.2,
             maps={"rgb": Image.fromarray(np.uint8(np.clip(texture, 0, 255)))})
    for name, rgb, roughness, metal, glow in (
        ("plaster", (.83, .80, .74), .91, 0, 0), ("ceiling", (.86, .85, .80), .85, 0, 0),
        ("olive", (.24, .36, .30), .56, 0, 0), ("olive_edge", (.18, .28, .23), .68, 0, 0),
        ("cabinet", (.75, .71, .62), .67, 0, 0), ("oak_trim", (.52, .35, .20), .62, 0, 0),
        ("chalk_tile", (.83, .83, .77), .45, .05, 0), ("grout", (.57, .55, .49), .91, 0, 0),
        ("rubber", (.065, .069, .065), .66, 0, 0), ("sink", (.49, .55, .57), .41, .54, 0),
        ("brass", (.63, .48, .24), .44, .42, 0), ("glass_dark", (.07, .075, .073), .33, .14, 0),
        ("mat", (.22, .27, .27), .93, 0, 0), ("mat_ribs", (.29, .34, .34), .88, 0, 0),
        ("cup_blue", (.16, .40, .46), .36, .04, 0), ("cup_steel", (.57, .65, .68), .33, .59, 0),
        ("linen", (.66, .55, .42), .93, 0, 0), ("linen_stripe", (.27, .38, .39), .90, 0, 0),
        ("glaze", (.79, .81, .73), .29, .03, 0), ("fruit", (.76, .35, .095), .66, 0, 0),
        ("terra", (.51, .29, .20), .77, 0, 0), ("leaves", (.15, .31, .17), .77, 0, 0),
        ("lamp", (1., .86, .62), .60, 0, 1.45), ("sky", (.58, .70, .83), .80, 0, 1.1),
        ("patio", (.52, .51, .44), .89, 0, 0),
    ):
        material(asset, name, rgb, roughness, metal, glow)


def shell(world):
    box(world, "oak_plank_floor", (.70, 0, -.013), (2.45, 2.20, .014), "oak_floor")
    box(world, "plaster_back", (-1.76, 0, 1.34), (.03, 2.23, 1.34), "plaster")
    box(world, "plaster_front", (3.16, 0, 1.34), (.03, 2.23, 1.34), "plaster")
    box(world, "plaster_splash_side", (.70, 2.23, 1.34), (2.46, .034, 1.34), "plaster")
    box(world, "plaster_ceiling", (.70, 0, 2.692), (2.47, 2.24, .021), "ceiling")
    # The window cut-out admits actual directional lighting. The dark frames cast its shadow.
    y = -2.23
    for tag, lo, hi in (("left", -1.76, -.98), ("right", 2.31, 3.17)):
        box(world, f"window_side_{tag}", ((lo + hi)/2, y, 1.34), ((hi-lo)/2, .035, 1.34), "plaster")
    box(world, "window_knee", (.665, y, .405), (1.645, .035, .405), "plaster")
    box(world, "window_header", (.665, y, 2.506), (1.645, .035, .174), "plaster")
    for i, x in enumerate((-.98, .115, 1.21, 2.31)):
        box(world, f"window_mullion_{i}", (x, y, 1.571), (.022, .036, .761), "rubber")
    for i, z in enumerate((.82, 1.68, 2.315)):
        box(world, f"window_rail_{i}", (.665, y, z), (1.644, .034, .016), "rubber")
    box(world, "window_sill", (.665, -2.19, .825), (1.69, .12, .026), "oak_trim")
    box(world, "patio_floor", (.7, -6.95, -.060), (5.2, 4.73, .026), "patio")
    box(world, "patio_wall", (.7, -5.91, .44), (3.6, .055, .45), "plaster")
    box(world, "outside_sky", (.7, -11.62, 2.07), (7.8, .02, 2.09), "sky")
    for i, x in enumerate((-1.45, -.48, .95, 2.06, 3.1)):
        ET.SubElement(world, "geom", name=f"garden_shrub_{i}", type="ellipsoid",
                      pos=nums((x, -5.6, .63)), size=".51 .36 .47", material="leaves",
                      contype="0", conaffinity="0")


def cabinets(world):
    for i, x in enumerate((-.58, .12, .82, 1.52, 2.22)):
        # Leave room under the sink opening for the recessed metal basin.
        case_top = .723 if i == 2 else .840
        box(world, f"wall_base_{i}", (x, 1.881, (.11 + case_top)/2), (.342, .30, (case_top - .11)/2), "cabinet")
        box(world, f"wall_kick_{i}", (x, 1.945, .055), (.34, .22, .052), "rubber")
        if i == 3:
            box(world, "oven_edge", (x, 1.561, .525), (.297, .028, .302), "sink")
            box(world, "oven_front", (x, 1.530, .49), (.274, .010, .228), "glass_dark")
            cylinder(world, "oven_rail", (x, 1.502, .684), .009, .24, "sink", axis=(1, 0, 0))
            for j in (-1, 1):
                cylinder(world, f"oven_knob_{j}", (x + j*.15, 1.524, .777), .022, .012, "glass_dark", axis=(0, 1, 0))
        else:
            for j, z in enumerate((.303, .625)):
                box(world, f"wall_drawer_{i}_{j}", (x, 1.555, z), (.334, .020, .147), "cabinet")
                cylinder(world, f"wall_pull_{i}_{j}", (x, 1.522, z+.087), .006, .103, "brass", axis=(1, 0, 0))
        if i != 3:
            box(world, f"upper_case_{i}", (x, 2.016, 1.968), (.341, .185, .329), "cabinet")
            for j in (-1, 1):
                xx = x + j*.171
                box(world, f"upper_door_{i}_{j}", (xx, 1.816, 1.968), (.164, .024, .316), "cabinet")
                cylinder(world, f"upper_knob_{i}_{j}", (xx - j*.087, 1.78, 1.744), .011, .011, "brass", axis=(0, 1, 0))
            box(world, f"under_cabinet_{i}", (x, 1.843, 1.627), (.26, .014, .009), "lamp")
    box(world, "splash_grout", (.82, 2.19, 1.26), (1.76, .025, .388), "grout")
    for j in range(4):
        for i in range(13):
            x = -.812 + i*.261 + (0 if j % 2 == 0 else .08)
            box(world, f"tile_{i}_{j}", (x, 2.161, 1.00+j*.164), (.127, .013, .078), "chalk_tile")
    for name, lo, hi in (("start", -.93, .42), ("end", 1.10, 2.57)):
        box(world, f"wall_worktop_{name}", ((lo+hi)/2, 1.866, .876), ((hi-lo)/2, .355, .024), "quartz")
    for tag, y, half_y in (("front", 1.565, .054), ("back", 2.117, .104)):
        box(world, f"sink_quartz_{tag}", (.76, y, .876), (.341, half_y, .024), "quartz")
    box(world, "sink_base", (.76, 1.82, .738), (.324, .199, .012), "sink")
    for sign in (-1, 1):
        box(world, f"sink_side_{sign}", (.76+sign*.328, 1.82, .815), (.014, .217, .079), "sink")
        box(world, f"sink_front_{sign}", (.76, 1.82+sign*.211, .815), (.335, .011, .079), "sink")
    cylinder(world, "sink_tap_base", (.78, 2.09, .92), .027, .021, "sink")
    cylinder(world, "sink_tap_riser", (.78, 2.09, 1.041), .012, .113, "sink")
    cylinder(world, "sink_tap_spout", (.78, 1.999, 1.15), .011, .094, "sink", axis=(0, 1, 0))
    cylinder(world, "sink_tap_end", (.78, 1.904, 1.118), .013, .034, "sink")
    box(world, "cooker_surface", (1.52, 1.805, .904), (.297, .235, .005), "glass_dark")
    box(world, "cooker_hood", (1.52, 1.951, 1.68), (.345, .238, .049), "sink")
    box(world, "cooker_hood_duct", (1.52, 2.044, 1.988), (.132, .118, .29), "sink")


def island(world):
    box(world, "island_toe_kick", (.68, .015, .066), (.225, .557, .061), "rubber")
    box(world, "island_case", (.69, .015, .492), (.26, .575, .375), "olive")
    box(world, "island_quartz_top", (.69, .015, TOP - .022), (.291, .619, .022), "quartz", collision=True)
    for i, y in enumerate((-.394, .015, .423)):
        for j, z in enumerate((.343, .678)):
            box(world, f"island_drawer_{i}_{j}", (.955, y, z), (.014, .194, .158), "olive_edge")
            box(world, f"island_panel_{i}_{j}", (.969, y, z), (.010, .182, .146), "olive")
            cylinder(world, f"island_pull_{i}_{j}", (.987, y, z + .09), .007, .09, "brass", axis=(0, 1, 0))
    box(world, "drying_mat", (*PLACE, (TOP + PAD_TOP)/2), (.109, .101, (PAD_TOP-TOP)/2), "mat", collision=True)
    for i, y in enumerate(np.linspace(PLACE[1]-.088, PLACE[1]+.088, 13)):
        box(world, f"drying_mat_rib_{i}", (PLACE[0], y, PAD_TOP-.001), (.101, .0016, .001), "mat_ribs")


def props(asset, world):
    # A plate and breakfast linen are staged clear of the two right-arm targets.
    plate = Mesh()
    plate.lathe(((.046, .002), (.061, .008), (.100, .016), (.105, .021), (.104, .024),
                 (.096, .024), (.075, .015), (.048, .008), (.002, .008)), n=40)
    mesh_geom(asset, world, "breakfast_plate", plate, "glaze", (.738, .291, TOP))
    for j, z in enumerate((.91, .918)):
        cylinder(world, f"folded_linen_{j}", (.56, .48, z), .061 - .004*j, .006, "linen")
    for i, y in enumerate((.455, .467, .501)):
        box(world, f"linen_stripe_{i}", (.56, y, .925), (.041, .0016, .001), "linen_stripe")
    board_quat = (.9962, 0, 0, .08716)
    box(world, "breakfast_board", (2.04, 1.774, .912), (.19, .125, .012), "oak_trim", quat=board_quat)
    bowl = Mesh()
    bowl.lathe(((.047, .002), (.069, .01), (.104, .058), (.102, .062), (.096, .061),
                (.060, .017), (.037, .012)), n=32)
    mesh_geom(asset, world, "breakfast_bowl", bowl, "glaze", (2.31, 1.83, TOP))
    for i, (x, y, z) in enumerate(((2.261, 1.82, .947), (2.33, 1.79, .949), (2.35, 1.87, .957))):
        ET.SubElement(world, "geom", name=f"orange_{i}", type="ellipsoid", pos=nums((x, y, z)),
                      size=".032 .031 .034", material="fruit", contype="0", conaffinity="0")
    for tag, (x, y, z) in (("window", (-.80, -2.116, .852)), ("counter", (-.57, 1.89, TOP))):
        cylinder(world, f"{tag}_plant_pot", (x, y, z+.065), .069, .065, "terra")
        cylinder(world, f"{tag}_pot_rim", (x, y, z+.127), .075, .012, "terra")
        for i, angle in enumerate(np.arange(6)*np.pi/3):
            dx, dy = .079*np.cos(angle), .079*np.sin(angle)
            ET.SubElement(world, "geom", name=f"{tag}_leaf_{i}", type="ellipsoid",
                          pos=nums((x+dx, y+dy, z + .20 + .018*(i%3))), size=".042 .028 .066",
                          euler=nums((np.sin(angle)*.63, np.cos(angle)*.63, angle)),
                          material="leaves", contype="0", conaffinity="0")


def cup(asset, world):
    body = ET.SubElement(world, "body", name="travel_cup", pos=nums((*PICK, TOP + CUP_HEIGHT/2)))
    ET.SubElement(body, "freejoint", name="travel_cup_free")
    ET.SubElement(body, "geom", name="travel_cup_collision", type="cylinder", group="3",
                  size=nums((CUP_RADIUS, CUP_HEIGHT/2)), rgba="0 0 0 0", mass=".082",
                  friction=".83 .02 .0001", condim="4")
    sleeve = Mesh()
    sleeve.lathe(((.019, -.046), (.0232, -.044), (.024, -.036), (.024, .033), (.0236, .036)), n=32)
    mesh_geom(asset, body, "cup_powder_coat", sleeve, "cup_blue")
    lining = Mesh()
    lining.lathe(((.021, -.046), (.021, -.045)), n=32)
    lining.lathe(((.0236, .036), (.024, .043), (.0236, .046), (.0212, .046),
                   (.0204, .038), (.018, .006), (.0001, .003)), n=32)
    mesh_geom(asset, body, "cup_brushed_rim", lining, "cup_steel")


def spot(world, name, pos, direction, intensity, rgb, *, shadow=False, cutoff=75):
    ET.SubElement(world, "light", name=name, type="spot", pos=nums(pos), dir=nums(direction),
                  diffuse=nums(rgb), intensity=str(intensity), softness=".62", cutoff=str(cutoff),
                  bulbradius=".34", castshadow=str(shadow).lower())


def lights(world):
    ET.SubElement(world, "light", name="window_sun", type="directional", dir="-.31 .92 -.46",
                  diffuse=".91 .90 .84", intensity="35300", bulbradius=".24", castshadow="true")
    for i, x in enumerate((-.68, 1.1, 2.51)):
        cylinder(world, f"ceiling_diffuser_{i}", (x, .65, 2.65), .078, .008, "lamp")
        spot(world, f"ceiling_pool_{i}", (x, .65, 2.626), (0, -.12, -1),
             78000, (.85, .74, .60), shadow=i == 1)
    for i, x in enumerate((-.58, .12, .82, 2.22)):
        spot(world, f"warm_strip_{i}", (x, 1.805, 1.594), (0, .34, -1), 5800, (.91, .70, .47))
    for i, x in enumerate((-.15, 1.45)):
        spot(world, f"window_wash_{i}", (x, -1.96, 1.99), (-.19, 1, -.36), 79000, (.76, .82, .86))
        spot(world, f"gi_ceiling_bounce_{i}", (x, -.18, 1.31), (0, .08, 1), 82400, (.79, .76, .67))
    # Reflected daylight on the upper cabinet fronts and the walls facing away from the window.
    spot(world, "gi_cabinet_daylight", (.80, .21, 1.92), (0, 1, .08), 155000, (.83, .84, .83), cutoff=86)
    spot(world, "gi_west_wall", (.10, -.29, 1.62), (-1, 0, .12), 131000, (.88, .85, .79), cutoff=84)
    spot(world, "gi_east_wall", (1.77, -.14, 1.55), (1, 0, .14), 112000, (.83, .82, .76), cutoff=84)
    for i, x in enumerate((-.40, 2.45)):
        spot(world, f"patio_skylight_{i}", (x, -4.50, 3.50), (0, -.55, -1), 82000,
             (.66, .75, .86), cutoff=79)
    spot(world, "gi_robot_fill", (1.52, .30, 1.35), (-1, -.16, -.12), 31500, (.78, .74, .67))


def camera(world, name, pos, target, fov):
    forward = np.asarray(target) - pos
    right = np.cross(forward, (0, 0, 1))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    up /= np.linalg.norm(up)
    ET.SubElement(world, "camera", name=name, pos=nums(pos), xyaxes=nums((*right, *up)), fovy=str(fov))


def build():
    scene = ET.Element("mujoco", model="home_kitchen_v0")
    ET.SubElement(scene, "compiler", angle="radian")
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    ET.SubElement(scene, "statistic", extent="10")
    asset = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    finishes(asset)
    shell(world)
    cabinets(world)
    island(world)
    props(asset, world)
    cup(asset, world)
    lights(world)
    camera(world, "overview", (2.58, -1.71, 1.78), (.60, .16, 1.09), 51)
    camera(world, "review_room", (-1.42, -1.82, 1.98), (1.18, .84, 1.12), 57)
    camera(world, "review_counter", (1.27, -.65, 1.42), (.56, -.01, .97), 47)
    camera(world, "review_sink", (1.89, .14, 1.59), (.68, 1.85, 1.25), 48)
    camera(world, "review_window", (2.5, 1.29, 1.71), (.37, -.84, 1.13), 54)
    ET.indent(scene)
    ET.ElementTree(scene).write(HERE / "scene.xml", encoding="unicode")
    layout = {
        "initial_joints": {"leg_joint1": .6, "leg_joint2": 1.2, "leg_joint3": .6,
                           "head_joint1": 0., "head_joint2": .45},
        "cameras": {"head": {"mount": {"fovy": 60}}},
        "layout": {"states": {"morning_01": {"travel_cup": [*PICK, TOP + CUP_HEIGHT/2, 1., 0., 0., 0.]}}},
        "objects": [{"name": "travel_cup", "half_extents": [CUP_RADIUS, CUP_RADIUS, CUP_HEIGHT/2],
                     "shape": "cylinder"}],
        "regions": {
            "mat_target": {"min": [PLACE[0]-.095, PLACE[1]-.090, PAD_TOP-.001],
                           "max": [PLACE[0]+.095, PLACE[1]+.090, PAD_TOP+.12]},
            "mat_support": {"min": [PLACE[0]-.109, PLACE[1]-.101, TOP],
                            "max": [PLACE[0]+.109, PLACE[1]+.101, PAD_TOP]},
        },
        "surfaces": {"mat_support": "drying_mat"},
        "worktop_m": TOP,
        "drying_mat_m": {"xy": list(PLACE), "top": PAD_TOP},
    }
    (HERE / "layout.yaml").write_text(yaml.safe_dump(layout, sort_keys=False), encoding="utf-8")


if __name__ == "__main__":
    build()
