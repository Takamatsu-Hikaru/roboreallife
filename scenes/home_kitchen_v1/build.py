"""Household kitchen tasks on the breakfast kitchen of home_kitchen_v0 (room, cabinetry, lights reused).

    python assets/build/home.py && python -m scenes.home_kitchen_v1.build

Writes three fixtures (the cup/drying-mat counter, the tea tray counter, and the tea tray counter with a
coffee tin) and one layout per task. Design: lead/tasks/H1-household-spec.md. Hashes are added by
tools/freeze_initial_states after scenes/home_kitchen_v1/tasks.py has written the task packages.
"""

import os
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml
from PIL import Image, ImageDraw

from assets.build.common import Mesh, nums
from rrl.assets.library import AssetLibrary
from scenes.home_kitchen_v0 import build as v0

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
V0 = v0.HERE
TOP = v0.TOP                                   # 0.90 m island top
STATES = [f"home_{i:02d}" for i in range(1, 11)]

# ---- L1: drying mat and glass tumbler
MAT = (.67, -.03)
MAT_HALF = (.08, .10, .0055)
MAT_TOP = TOP + 2 * MAT_HALF[2]                # 0.911
GLASS_CORNERS = {"A": (.63, -.09), "B": (.71, -.09), "C": (.63, .03), "D": (.71, .03)}

# ---- L2-L4: tea tray with six printed pads
TEAS = (("tea_black", "红茶", "#b3322a"), ("tea_green", "绿茶", "#3d8a46"), ("tea_oolong", "乌龙", "#b8832a"),
        ("tea_puer", "普洱", "#6e4330"), ("tea_white", "白茶", "#7f8c93"), ("tea_flower", "花茶", "#c4567c"))
KEYS = [k for k, _, _ in TEAS]
TRAY = (.6725, 0.)
TRAY_HALF = (.08, .135, .005)
TRAY_TOP = TOP + 2 * TRAY_HALF[2]              # 0.910
PAD_HALF = (.032, .032, .001)
PAD_TOP = TRAY_TOP + 2 * PAD_HALF[2]           # 0.912
# Rows 8.5 cm apart: at 7.5 cm the hand's palm (4.6 mm below the TCP, 6.6 cm towards the robot at
# pitch 80) grazed front-row lids while placing into the back row (H1 r3).
SLOTS = {"tea_black": (.63, -.09), "tea_green": (.63, 0.), "tea_oolong": (.63, .09),
         "tea_puer": (.715, -.09), "tea_white": (.715, 0.), "tea_flower": (.715, .09)}
SLOT_HALF = (.04, .045)
SPOTS = [(.47, -.09), (.47, 0.), (.47, .09), (.545, -.09), (.545, 0.), (.545, .09)]
TIN_HALF_Z = .05
JITTER_XY = (-.006, 0., .006)
JITTER_YAW = (-10, -5, 0, 5, 10)


def pose(x, y, z, yaw_deg=0.):
    h = np.radians(yaw_deg) / 2
    return [round(float(v), 6) for v in (x, y, z, np.cos(h), 0., 0., np.sin(h))]


def box(parent, name, pos, half, material, *, collision=False):
    return ET.SubElement(parent, "geom", name=name, type="box", pos=nums(pos), size=nums(half),
                         material=material, contype=str(int(collision)), conaffinity=str(int(collision)))


def mesh_geom(asset, body, name, mesh, material):
    mesh.save(HERE / f"{name}.obj")
    ET.SubElement(asset, "mesh", name=name, file=f"{name}.obj")
    ET.SubElement(body, "geom", name=name, type="mesh", mesh=name, material=material,
                  contype="0", conaffinity="0", density="0")


def texture_material(asset, name, image, roughness):
    image.save(HERE / f"{name}.png", optimize=True)
    ET.SubElement(asset, "texture", name=f"{name}_rgb", type="2d", file=f"{name}.png")
    mat = ET.SubElement(asset, "material", name=name, rgba="1 1 1 1", roughness=str(roughness), metallic="0")
    ET.SubElement(mat, "layer", role="rgb", texture=f"{name}_rgb")


def font(size):
    """The bold CJK face the asset builders use (RRL_FONT_BOLD on the nodes)."""
    from PIL import ImageFont
    path = os.environ.get("RRL_FONT_BOLD", "C:/Windows/Fonts/msyhbd.ttc")
    return ImageFont.truetype(path, size)


def pad_art(name, ink, seed):
    """Cork coaster: grain, a thin ring in the tea's colour, its name in 22 mm characters."""
    rng = np.random.default_rng(seed)
    base = np.tile(np.array([196., 160., 116.]), (256, 256, 1)) + rng.normal(0, 7, (256, 256, 1))
    flecks = rng.integers(0, 256, (900, 2))
    base[flecks[:, 0], flecks[:, 1]] -= rng.uniform(20, 45, (900, 1))
    im = Image.fromarray(np.uint8(np.clip(base, 0, 255)))
    d = ImageDraw.Draw(im)
    d.ellipse((14, 14, 242, 242), outline=ink, width=7)
    d.ellipse((34, 34, 222, 222), fill="#f3ece0")
    # 256 px over 64 mm (4 px/mm): 88 px characters are 22 mm tall.
    d.text((128, 130), name, font=font(88), fill=ink, anchor="mm")
    return im


def kitchen():
    """The v0 room with the island cleared of the demo's mat and cup; v0 textures referenced in place."""
    scene = ET.Element("mujoco", model="home_kitchen_v1")
    ET.SubElement(scene, "compiler", angle="radian")
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    ET.SubElement(scene, "statistic", extent="10")
    asset = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    v0.finishes(asset)
    v0.shell(world)
    v0.cabinets(world)
    v0.island(world)
    v0.props(asset, world)
    v0.lights(world)
    for node in list(world):
        # The demo's plate and linen on the island have no collision; the arms could pass through them.
        if node.get("name", "").startswith(("drying_mat", "breakfast_plate", "folded_linen", "linen_stripe")):
            world.remove(node)
    # v0's helpers wrote their textures and meshes beside v0's scene.xml.
    for node in asset:
        if "file" in node.attrib:
            node.set("file", f"../home_kitchen_v0/{node.get('file')}")
    v0.camera(world, "overview", (2.58, -1.71, 1.78), (.60, .16, 1.09), 51)
    v0.camera(world, "review_counter", (1.27, -.65, 1.42), (.56, -.01, .97), 47)
    v0.camera(world, "review_top", (.56, 0., 2.05), (.64, 0., .9), 52)
    v0.camera(world, "review_side", (.62, -.95, 1.35), (.62, 0., .95), 50)
    return scene, asset, world


def add_mat(world):
    box(world, "drying_mat", (*MAT, TOP + MAT_HALF[2]), MAT_HALF, "mat", collision=True)
    for i, y in enumerate(np.linspace(MAT[1] - .088, MAT[1] + .088, 13)):
        box(world, f"drying_mat_rib_{i}", (MAT[0], y, MAT_TOP - .001), (.072, .0016, .001), "mat_ribs")


def add_tray(asset, world):
    ET.SubElement(asset, "material", name="walnut", rgba=".42 .27 .16 1", roughness=".55", metallic="0")
    ET.SubElement(asset, "material", name="walnut_edge", rgba=".34 .21 .12 1", roughness=".6", metallic="0")
    box(world, "tea_tray", (*TRAY, TOP + TRAY_HALF[2]), TRAY_HALF, "walnut", collision=True)
    # Decorative rim: 6 mm tall, 4 mm thick, visual only, well clear of every pad (>= 37 mm from a tin).
    hx, hy, _ = TRAY_HALF
    for s in (-1, 1):
        box(world, f"tea_tray_rim_x{int(s > 0)}", (TRAY[0] + s * (hx - .002), TRAY[1], TRAY_TOP + .003),
            (.002, hy, .003), "walnut_edge")
        box(world, f"tea_tray_rim_y{int(s > 0)}", (TRAY[0], TRAY[1] + s * (hy - .002), TRAY_TOP + .003),
            (hx - .004, .002, .003), "walnut_edge")
    full = [(0, 0), (1, 0), (1, 1), (0, 1)]
    flat = [(.02, .02)] * 4
    for i, (key, name, ink) in enumerate(TEAS):
        x, y = SLOTS[key]
        texture_material(asset, f"pad_{key}", pad_art(name, ink, 900 + i), .82)
        box(world, f"pad_{key}", (x, y, TRAY_TOP + PAD_HALF[2]), PAD_HALF, f"pad_{key}", collision=True).set(
            "rgba", "0 0 0 0")
        art = Mesh()
        # +Z face shows the print upright to a camera looking along +X (as on the gum caps).
        art.box((x, y, PAD_TOP - .0004), (2 * PAD_HALF[0], 2 * PAD_HALF[1], .0008),
                face_uv=[flat, flat, flat, flat, full, flat])
        body = world
        mesh_geom(asset, body, f"pad_{key}_print", art, f"pad_{key}")
    # The collision pads are invisible; their sides show cork.
    ET.SubElement(asset, "material", name="cork_side", rgba=".72 .58 .42 1", roughness=".85", metallic="0")
    for key in KEYS:
        x, y = SLOTS[key]
        box(world, f"pad_{key}_side", (x, y, TRAY_TOP + PAD_HALF[2] - .0002),
            (PAD_HALF[0] - .0002, PAD_HALF[1] - .0002, PAD_HALF[2] - .0002), "cork_side")


def region(lo, hi):
    return {"min": np.round(lo, 5).tolist(), "max": np.round(hi, 5).tolist()}


def tea_regions():
    regions, surfaces = {}, {}
    hx, hy = SLOT_HALF
    for key, (x, y) in SLOTS.items():
        regions[f"slot_{key}"] = region([x - hx, y - hy, TRAY_TOP + .001], [x + hx, y + hy, 1.10])
        regions[f"slot_{key}_floor"] = region([x - hx, y - hy, .87], [x + hx, y + hy, PAD_TOP + .001])
        surfaces[f"slot_{key}_floor"] = f"pad_{key}"
    # The whole island top (the tray stands on it but is its own support): "anywhere on the counter"
    # (independent review B1: x <= 0.59 failed a coffee tin set down beside the tray).
    regions["counter"] = region([.40, -.60, TOP - .01], [.98, .63, 1.10])
    regions["counter_floor"] = region([.40, -.60, .86], [.98, .63, TOP + .001])
    surfaces["counter_floor"] = "island_quartz_top"
    return regions, surfaces


def jitter(state_index, spot_index):
    """Pose offsets keyed by state and spot only, never by which tin stands there."""
    k = 7 * state_index + 3 * spot_index
    return JITTER_XY[k % 3], JITTER_XY[(k // 3) % 3], JITTER_YAW[(k + state_index) % 5]


def home_pose(key, state_index):
    x, y = SLOTS[key]
    return pose(x, y, PAD_TOP + TIN_HALF_Z, (-4, 0, 4)[(state_index + KEYS.index(key)) % 3])


def spot_pose(spot, state_index):
    dx, dy, yaw = jitter(state_index, spot)
    x, y = SPOTS[spot]
    return pose(x + dx, y + dy, TOP + TIN_HALF_Z, yaw)


def blind_gets_target(out, spots):
    """The blind policy fills the empty pads in slot order with the tins in counter-spot order. The
    target (tea_0) is the out tea first in slot order, so the blind policy places it right exactly when
    it stands on the lowest-numbered occupied spot."""
    order = [k for _, k in sorted(zip(spots, out))]
    return order[0] == sorted(out, key=KEYS.index)[0]


def choose(rng, out_count, n=10, tries=100000, front_needed=False):
    """Pick which teas are out and where they stand: balanced, blind mapping never fully right.
    front_needed: every state has at least one front-row tea out (its pad takes the L4 coffee tin)."""
    subsets = [c for c in combinations(KEYS, out_count) if not front_needed or set(c) & set(KEYS[:3])]
    for _ in range(tries):
        # Five out of six has only six subsets: the ten states repeat some (each tea home once or twice).
        picks = [subsets[i] for i in rng.choice(len(subsets), n, replace=len(subsets) < n)]
        counts = [sum(k in p for p in picks) for k in KEYS]
        if max(counts) - min(counts) > 1:
            continue
        rows = []
        for p in picks:
            spots = [int(s) for s in rng.choice(6, out_count, replace=False)]
            rows.append((list(p), spots))
        # The blind wrong solution must misplace the target in every state (its declared failures are
        # the target's), which also means it is never fully right.
        if any(blind_gets_target(out, spots) for out, spots in rows):
            continue
        # The first tea to return (tea_0) must stand on at least four different spots across states.
        if len({spots[0] for _, spots in rows}) < 4:
            continue
        return rows
    raise RuntimeError("no balanced state table found")


def tea_states(rows, coffee=None):
    states, binds = {}, {}
    for i, (state, (out, spots)) in enumerate(zip(STATES, rows)):
        poses = {k: home_pose(k, i) for k in KEYS if k not in out}
        for k, s in zip(out, spots):
            poses[k] = spot_pose(s, i)
        if coffee is not None:
            where = coffee[i]
            if isinstance(where, str):       # sitting on the pad of an out tea
                x, y = SLOTS[where]
                poses["coffee_tin"] = pose(x, y, PAD_TOP + TIN_HALF_Z, (3, -3)[i % 2])
            else:                            # on a free counter spot
                poses["coffee_tin"] = spot_pose(where, i)
        states[state] = poses
        ordered = sorted(out, key=KEYS.index)
        bind = {"target": ordered[0]}
        for j, k in enumerate(ordered):
            bind.update({f"tea_{j}": k, f"slot_{j}": f"slot_{k}", f"floor_{j}": f"slot_{k}_floor"})
        binds[state] = bind
    return states, binds


def box_states():
    """Food box on the near half of the island, glass tumbler in one corner of the mat."""
    corners = "ABCDBADCAC"
    starts = [(.47, -.09), (.50, .03), (.47, .09), (.50, -.09), (.47, -.03),
              (.50, .09), (.47, .03), (.50, -.03), (.47, .09), (.50, .03)]
    states = {}
    for i, (state, corner, (x, y)) in enumerate(zip(STATES, corners, starts)):
        dx, dy, yaw = jitter(i, 0)
        gx, gy = GLASS_CORNERS[corner]
        states[state] = {"food_box": pose(x + dx, y + dy, TOP + .03, yaw),
                         "glass_tumbler": pose(gx, gy, MAT_TOP + .0475)}
    return states


def write(scene, name):
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(HERE / name, encoding="utf-8", xml_declaration=True)


def config(file, what, layout, objects, regions, surfaces, extra):
    data = dict(
        initial_joints={"leg_joint1": .6, "leg_joint2": 1.2, "leg_joint3": .6, "head_joint1": 0., "head_joint2": .45},
        cameras={"head": {"mount": {"fovy": 60}}},
        layout=layout, objects=objects, regions=regions, surfaces=surfaces, kitchen={"top_m": TOP, **extra})
    (HERE / file).write_text(f"# Household kitchen, {what}. Generated by scenes/home_kitchen_v1/build.py.\n"
                             + yaml.safe_dump(data, sort_keys=False, default_flow_style=None, allow_unicode=True),
                             encoding="utf-8")


def build():
    lib = AssetLibrary(REPO / "assets/home")

    def place(scene, objects, key, pos):
        lib.place(scene, key, key, pos, dynamic=True, file_base=HERE)
        half = (np.array(lib.meta(key)["dimensions_m"]) / 2).round(5).tolist()
        objects.append(dict(name=key, half_extents=half, **({"shape": "cylinder"}
                                                            if key == "glass_tumbler" else {})))

    # L1 fixture
    scene, asset, world = kitchen()
    add_mat(world)
    cup_objects = []
    place(scene, cup_objects, "food_box", (.47, -.09, TOP + .03))
    place(scene, cup_objects, "glass_tumbler", (*GLASS_CORNERS["A"], MAT_TOP + .0475))
    write(scene, "scene_cup.xml")
    mx, my = MAT
    hx, hy, _ = MAT_HALF
    cup_regions = {"mat": region([mx - hx, my - hy, MAT_TOP - .001], [mx + hx, my + hy, 1.03]),
                   "mat_floor": region([mx - hx, my - hy, .87], [mx + hx, my + hy, MAT_TOP + .001])}
    config("layout_cup.yaml", "food box to the drying mat", {"states": box_states()}, cup_objects,
           cup_regions, {"mat_floor": "drying_mat"}, {"mat_xy_m": list(MAT), "mat_top_m": MAT_TOP})

    # L2-L4 fixtures
    regions, surfaces = tea_regions()
    extra = {"tray_top_m": TRAY_TOP, "pad_top_m": PAD_TOP, "slots": {k: list(v) for k, v in SLOTS.items()},
             "spots": [list(s) for s in SPOTS]}
    for name, with_coffee in (("scene_tea.xml", False), ("scene_tea_coffee.xml", True)):
        scene, asset, world = kitchen()
        add_tray(asset, world)
        objects = []
        for i, key in enumerate(KEYS):
            place(scene, objects, key, (*SLOTS[key], PAD_TOP + TIN_HALF_Z))
        if with_coffee:
            place(scene, objects, "coffee_tin", (*SPOTS[0], TOP + TIN_HALF_Z))
        write(scene, name)
        if not with_coffee:
            tea_objects = objects
        else:
            coffee_objects = objects

    rng = np.random.default_rng(20261126)
    l2 = choose(rng, 3)
    l3 = choose(rng, 5)
    # Coffee: on a front-row pad of an out tea in eight states, on a free counter spot in two. States 1-3
    # (where admission runs the wrong solutions) all have the intruder and must differ from each other in
    # the target tea, its spot and the coffee's pad (independent review S3: they were one layout three times).
    picks = (0, 2, 1, None, 1, 0, 2, 2, None, 1)
    while True:
        l4 = choose(rng, 3, front_needed=True)
        coffee = []
        for i, ((out, spots), pick) in enumerate(zip(l4, picks)):
            if pick is None:
                coffee.append(next(s for s in range(6) if s not in spots))
            else:
                # Front-row pads only: lifting a sagging tin off the back row needs > 1.17 m to clear the
                # front-row lids, beyond the arm's reach over x 0.715 (H1 r6, L4 home_03).
                front = [k for k in sorted(out, key=KEYS.index) if k in KEYS[:3]]
                coffee.append(front[pick % len(front)])
        first = []
        for i, (out, spots) in enumerate(l4[:3]):
            target = sorted(out, key=KEYS.index)[0]
            first.append((target, spots[out.index(target)], coffee[i]))
        if all(len({row[j] for row in first}) == 3 for j in range(3)):
            break
    bindings = {}
    for file, what, rows, objects, cof in (
            ("layout_tea_return.yaml", "three tea tins back to the tray", l2, tea_objects, None),
            ("layout_tea_all.yaml", "five tea tins back to the tray", l3, tea_objects, None),
            ("layout_tea_misplaced.yaml", "tea tins back, coffee tin off the tray", l4, coffee_objects, coffee)):
        states, binds = tea_states(rows, cof)
        bindings[file] = binds
        config(file, what, {"states": states}, objects, regions, surfaces, extra)
    (HERE / "bindings.yaml").write_text("# Per-state bindings for the task generator. Generated by build.py.\n"
                                        + yaml.safe_dump(bindings, sort_keys=False), encoding="utf-8")


if __name__ == "__main__":
    build()
