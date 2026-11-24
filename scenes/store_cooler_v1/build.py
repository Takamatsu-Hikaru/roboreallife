"""Convenience-store walk-in cooler, v1 (docs/scene-store-spec.md). Regenerate on a node with
    python -m scenes.store_cooler_v1.build

World frame: Galbot stands at the origin facing +X along a 0.95 m corridor. The store-side gravity
lanes are on its right (-Y): three bays whose loading ends face the corridor, sloping down toward the
store doors. The stock shelf is on its left (+Y). The robot turns its waist (leg_joint4, +-91 deg) to
face either side. Lanes are numbered 1-7 within the middle bay, left to right as seen when facing the
lanes (lane 1 is at +X), and the number is printed on a tag under each lane's loading end.

One scene family, one variant per task (scenes/store_cooler_v1/<variant>/): the room, fixtures and
lighting are identical; the variants differ in which bottles exist, which are dynamic, and the
per-state layouts.
"""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml
from PIL import Image, ImageDraw

from rrl.assets.library import AssetLibrary
from scenes.pharmacy_v0.shopfit import numbers

HERE = Path(__file__).resolve().parent
ASSETS = Path(__file__).resolve().parents[2] / "assets"
COOLER, DRINKS = AssetLibrary(root=ASSETS / "cooler"), AssetLibrary(root=ASSETS / "drinks")
# Static set dressing uses low-detail stand-ins (assets/build/drinks_lod.py): ~500 instead of
# ~16,700 faces per bottle, so a thousand-bottle wall renders in reasonable CPU time.
DRESSING = AssetLibrary(root=ASSETS / "drinks_lod")

BAY = COOLER.meta("gravity_bay")
SHELF = COOLER.meta("stock_shelf")
ROOM = COOLER.meta("cooler_room")
SLOPE = np.radians(BAY["slope_deg"])
# Half corridor width (bay and shelf loading edges). 1.10 m corridor: at 0.95 m (reference-photo
# estimate 0.8-1.0 m) the idle elbow of the 0.6 m-wide Galbot torso swept into the shelves during
# the 178-degree waist turn and stalled the waist (store_v1_ref4/ref5).
EDGE = .55
BAY_X = [-BAY["dimensions_m"][1], 0., BAY["dimensions_m"][1]]   # three bays, the middle one is worked
# Two stock-shelf units with a 0.32 m gap beside the robot: with the units butted at x = 0 a post
# stood where the idle left elbow sweeps during the 178-degree waist turn, and the waist stalled
# against it at -0.67 rad (tools/replay_probe, store_v1_ref4).
SHELF_X = [-.66, .66]
BOTTLE_R, BOTTLE_H = .0325, DRINKS.meta("drink_v1_01")["dimensions_m"][2]
# Bottle spacing in a lane: diameter + 0.5 mm. With 67 mm a full lane kept creeping forward after
# reset (up to 21 mm, misplaced task) and read as disturbed.
PITCH = .0655
# The robot.yaml ready pose puts the hands at y = +-0.47 m, on the shelves of a 0.95 m corridor.
# Tucked: TCPs at (0.38, +-0.30, 1.18), solved in 8 small steps from ready (tools/arm_pose, largest
# joint step 0.29 rad, no IK branch switch).
TUCKED = {"right_arm_joint1": .447, "right_arm_joint2": -1.3388, "right_arm_joint3": .1756, "right_arm_joint4": 2.456,
          "right_arm_joint5": 2.7086, "right_arm_joint6": -.5587, "right_arm_joint7": -.0366,
          "left_arm_joint1": -.444, "left_arm_joint2": 1.338, "left_arm_joint3": -.1809, "left_arm_joint4": -2.4551,
          "left_arm_joint5": -2.7115, "left_arm_joint6": .5578, "left_arm_joint7": .0352}
SKUS = [f"drink_v1_{i:02d}" for i in range(1, 13)]


def quat_mul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return (w1*w2 - x1*x2 - y1*y2 - z1*z2, w1*x2 + x1*w2 + y1*z2 - z1*y2,
            w1*y2 - x1*z2 + y1*w2 + z1*x2, w1*z2 + x1*y2 - y1*x2 + z1*w2)


def yaw_q(deg):
    a = np.radians(deg) / 2
    return (np.cos(a), 0., 0., np.sin(a))


def pitch_q(rad):
    return (np.cos(rad / 2), 0., np.sin(rad / 2), 0.)


def plain(value):
    """NumPy scalars and arrays to plain Python, so YAML can write the config."""
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [plain(v) for v in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


# ------------------------------------------------------------------ geometry helpers
def lane_world_x(lane):
    """World X of lane 1..7 in the middle bay (lane 1 at +X)."""
    centres = BAY["lane_centres_y_m"]          # bay-local Y, which maps to world +X (bay yaw -90)
    return round(BAY_X[1] + sorted(centres, reverse=True)[lane - 1], 4)


def lane_pose(level, lane, slot, spin=0.):
    """Pose of a bottle standing in a lane: slot 0 rests against the front stop.

    Bay-local (lx, ly, lz) maps to world (x0 + ly, -EDGE - lx, lz). The bottle's axis follows the
    shelf normal, which leans toward the store (-Y)."""
    top = BAY["shelf_back_heights_m"][level]
    depth = BAY["shelf_depth_m"]
    lx_base = depth - .008 - BOTTLE_R - .006 - slot * PITCH      # base centre on the shelf
    lz_base = top - lx_base * np.tan(SLOPE)
    lx = lx_base + BOTTLE_H / 2 * np.sin(SLOPE)
    lz = lz_base + BOTTLE_H / 2 * np.cos(SLOPE) + .0005
    pos = (lane_world_x(lane), -EDGE - lx, lz)
    # Bay yaw -90 deg, the shelf pitch about bay-local Y, then a spin about the bottle's own axis.
    # Labels face the store (bottle -X -> world -Y), as stocked.
    q = quat_mul(quat_mul(yaw_q(-90), pitch_q(SLOPE)), yaw_q(spin))
    return [round(float(v), 5) for v in pos], [round(float(v), 6) for v in q]


def stock_pos(level, x, row=0):
    top = SHELF["shelf_heights_m"][level]
    y = EDGE + .007 + BOTTLE_R + .014 + row * .075
    return [round(float(x), 4), round(float(y), 4), top]


# ------------------------------------------------------------------ scene pieces
def font(size, bold=False):
    import os
    from PIL import ImageFont
    return ImageFont.truetype(os.environ["RRL_FONT_BOLD" if bold else "RRL_FONT"], size)


def lane_tags(world, assets, out, level):
    """Yellow number tags under the loading end of each middle-bay lane, facing the corridor."""
    top = BAY["shelf_back_heights_m"][level]
    body = ET.SubElement(world, "body", name=f"lane_tags_{level}", pos=f"0 {-EDGE + .003} {top - .022}",
                         quat=numbers(yaw_q(-90)))
    for lane in range(1, 8):
        name = f"lane_tag_{level}_{lane}"
        img = Image.new("RGB", (192, 80), "#f2c230")
        d = ImageDraw.Draw(img)
        d.rectangle((0, 0, 191, 79), outline="#2b2b2b", width=5)
        d.text((96, 42), f"{lane}", font=font(54, True), fill="#1b1b1b", anchor="mm")
        img.save(out / f"{name}.png")
        w, h = .05, .021
        verts = [(x, y, z) for x in (0, .002) for y, z in ((w/2, -h/2), (-w/2, -h/2), (-w/2, h/2), (w/2, h/2))]
        ET.SubElement(assets, "mesh", name=name, vertex=numbers(np.ravel(verts)),
                      face="0 1 2 0 2 3 4 7 6 4 6 5 0 4 5 0 5 1 1 5 6 1 6 2 2 6 7 2 7 3 3 7 4 3 4 0",
                      texcoord="0 1 1 1 1 0 0 0 0 1 1 1 1 0 0 0")
        ET.SubElement(assets, "texture", name=name, type="2d", file=f"{name}.png")
        ET.SubElement(assets, "material", name=name, texture=name, roughness=".7", specular=".08")
        # Tag-local -X faces the corridor after the body's yaw; local Y runs along world +X.
        ET.SubElement(body, "geom", name=name, type="mesh", mesh=name, material=name,
                      pos=numbers((0, lane_world_x(lane), 0)), contype="0", conaffinity="0")


def lights(world):
    # Warm ceiling lamps over the corridor (about 3000-3500 K, reference photos 21/03) and the cold
    # store light (about 5500 K). The store lights sit between the glass doors and the bays so the
    # doors do not shadow them; their shadows through the bottles and shelves are the light leaks
    # seen in reference photos 06/08.
    for i, x in enumerate((-.6, .6)):
        # A 0.62 m tube lamp: bulbradius softens its shadow edges.
        ET.SubElement(world, "light", name=f"lamp_{i}", pos=f"{x} 0 2.2", dir="0 0 -1", type="spot",
                      diffuse="1 .84 .64", intensity="26000", cutoff="80", castshadow="true", bulbradius=".25")
    # Store spots at 5000 (14000 left a glare spot on the customer side); a weak shadowless
    # directional light from the store gives the customer-facing bottle fronts their brightness.
    for i, x in enumerate((-.7, 0., .7)):
        ET.SubElement(world, "light", name=f"store_{i}", pos=f"{x} -1.195 1.25", dir="0 1 -.08", type="spot",
                      diffuse=".86 .91 1", intensity="5000", cutoff="85", castshadow=str(i == 1).lower())
    ET.SubElement(world, "light", name="store_fill", pos="0 -1.4 1.5", dir="0 1 -.2", type="directional",
                  diffuse=".80 .85 .95", intensity="18000", castshadow="false")
    ET.SubElement(world, "light", name="fill", pos="0 .6 2", dir="0 -.3 -1", type="directional",
                  diffuse=".55 .52 .48", intensity="30000", castshadow="false")


def camera(world, name, eye, look, fovy):
    eye, look = np.asarray(eye, float), np.asarray(look, float)
    f = look - eye
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r)
    u = np.cross(r, f); u /= np.linalg.norm(u)
    ET.SubElement(world, "camera", name=name, pos=numbers(eye), xyaxes=numbers((*r, *u)), fovy=str(fovy))


def overview(world):
    # Observer cameras for review only (never given to the subject). tools/panorama renders every
    # camera whose name starts with "review_".
    camera(world, "overview", (-1.15, .40, 1.85), (.25, -.25, 1.0), 66)
    camera(world, "review_corridor", (1.25, .05, 1.65), (-.2, -.05, 1.0), 66)
    camera(world, "review_lanes", (.05, .40, 1.45), (.0, -.75, 1.05), 70)
    camera(world, "review_stock", (.25, -.40, 1.40), (.35, .70, 1.0), 70)
    camera(world, "review_customer", (.05, -1.42, 1.35), (.0, -.40, 1.05), 70)
    camera(world, "review_top", (.10, .0, 2.20), (.10, -.05, .30), 80)


def build_variant(name, *, lanes, stock, layout, regions, surfaces, extra=None):
    """lanes: {(level, lane): [sku, ...]} front to back; stock: [(level, x, row, sku, instance)].
    Lane bottles on WORK levels and every stock bottle in `stock` are dynamic (task objects)."""
    out = HERE / name
    out.mkdir(parents=True, exist_ok=True)
    scene = ET.Element("mujoco", model=f"store_cooler_v1_{name}")
    # Elliptic cones + noslip hold half-kilogram bottles in a force-capped gripper (lesson from v0).
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene, "asset")
    world = ET.SubElement(scene, "worldbody")
    objects = []

    def place(lib, asset, inst, pos, *, dynamic=False, yaw=0, quat=None):
        lib.place(scene, asset, inst, pos, dynamic=dynamic, yaw=yaw, quat=quat, file_base=out)
        if dynamic:
            objects.append(dict(name=inst, shape="cylinder",
                                half_extents=(np.array(DRINKS.meta(asset)["dimensions_m"]) / 2).round(5).tolist()))

    place(COOLER, "cooler_room", "room", (0, 0, 0))
    for i, x in enumerate(BAY_X):
        place(COOLER, "gravity_bay", f"bay{i}", (x, -EDGE, 0), yaw=-90)
    for i, x in enumerate(SHELF_X):
        place(COOLER, "stock_shelf", f"shelf{i}", (x, EDGE, 0), yaw=90)
    dynamic_levels = {level for level, _ in lanes}
    # Set dressing: every lane of every bay holds bottles; only the work lanes are dynamic.
    rng = np.random.default_rng(7)
    for b, bx in enumerate(BAY_X):
        for level in range(len(BAY["shelf_back_heights_m"])):
            for lane in range(1, 8):
                if b == 1 and (level, lane) in lanes:
                    skus = lanes[level, lane]
                else:
                    skus = [SKUS[(lane * 3 + level * 5 + b) % 12]] * int(rng.integers(3, 8))
                for k, sku in enumerate(skus):
                    pos, q = lane_pose(level, lane, k, spin=float(rng.uniform(-25, 25)))
                    pos[0] += bx - BAY_X[1]
                    dyn = b == 1 and (level, lane) in lanes
                    inst = f"l{level}_{lane}_{k}" if dyn else f"s{b}_{level}_{lane}_{k}"
                    place(DRINKS if dyn else DRESSING, sku, inst, pos, dynamic=dyn, quat=q)
    # Stock shelves: full rows of each SKU behind the front row, front row from `stock`. Bottles
    # stand on the shelf (origin at the bottle's centre; they were half sunk into it before).
    # The row right behind the working front row is dynamic and judged like the rest of the task
    # objects: a hand reaching for a front-row bottle is the thing most likely to push it.
    # Everything else is static set dressing (out of the arm's way; a known limit of the scene).
    for level in range(len(SHELF["shelf_heights_m"])):
        for unit, sx in enumerate(SHELF_X):
            for c, x in enumerate(np.arange(sx - .44, sx + .44, .08)):
                for row in (1, 2, 3, 4):
                    sku = SKUS[(c + 2 * level + 5 * unit) % 12]
                    p = stock_pos(level, x, row)
                    pos = (p[0], p[1], round(p[2] + BOTTLE_H / 2 + .0005, 5))
                    if level == STOCK_LEVEL and unit == 1 and row == 1:
                        place(DRINKS, sku, f"r1_{c}", pos, dynamic=True, yaw=90)
                    else:
                        place(DRESSING, sku, f"k{unit}_{level}_{c}_{row}", pos, yaw=90 + rng.uniform(-8, 8))
    for level, x, row, sku, inst in stock:
        p = stock_pos(level, x, row)
        place(DRINKS, sku, inst, (p[0], p[1], p[2] + BOTTLE_H / 2 + .0005), dynamic=True, yaw=90)
    for level in dynamic_levels:
        lane_tags(world, assets, out, level)
    lights(world)
    overview(world)
    config = dict(
        initial_joints={"leg_joint1": .30, "leg_joint2": .60, "leg_joint3": .30, "head_joint1": 0., "head_joint2": .20,
                        **TUCKED},
        cameras={"head": {"mount": {"fovy": 68}}},
        layout=layout, regions=regions, surfaces=surfaces, objects=objects, **(extra or {}))
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(out / "scene.xml", encoding="utf-8", xml_declaration=True)
    (out / "layout.yaml").write_text("# Generated by scenes/store_cooler_v1/build.py\n"
                                     + yaml.safe_dump(plain(config), sort_keys=False, default_flow_style=None,
                                                      allow_unicode=True), encoding="utf-8")


# ------------------------------------------------------------------ variants
WORK_LEVEL = 3          # lane shelf whose loading end is at 1.12 m (reach-probed)
# Stock shelf at 1.24 m (eye level): the whole front row x = 0.05-0.47 m is inside the right hand's
# reach with the waist turned; at 0.90 m only the far end is, at the edge of the IK's reach.
STOCK_LEVEL = 3
# Front-row slots on the stock shelf: the right hand reaches x = 0.19-0.47 m at this height with the
# waist turned (tools/reach_waist); 10.5 cm apart so the half-open four-bar fingers clear the
# neighbours (9.5 cm grazed them by 2-4 mm in tools/path_check).
STOCK_XS = [.27, .375, .48, .585]           # clear of the post at x = 0.175; all reachable (reach_waist)
TARGET_LANE = 4


def lane_regions(level, lane, prefix="lane"):
    """Axis-aligned boxes for one lane: the slot a standing bottle must fit in (loading end to the
    stop) and the shelf under it, whose contact counts as support."""
    top = BAY["shelf_back_heights_m"][level]
    depth = BAY["shelf_depth_m"]
    front = top - depth * np.tan(SLOPE)
    x = lane_world_x(lane)
    # Half the clear width between the divider faces (88 mm lane, 3 mm dividers) plus 1 mm for soft
    # contact. With 2 mm less, a bottle resting against a divider read as "outside" by 0.3 mm
    # (store_v1_ref8, tools/why_region).
    w = BAY["lane_width_m"] / 2 - .0015 + .001
    # Toward the store the slot reaches 3 cm past the stop: a bottle resting on the stop stands
    # square to the 7-degree shelf, so its top leans about 2.5 cm out over the stop line
    # (empty-lane task: a bottle at the stop read as outside by 12 mm).
    return {prefix: {"min": [round(x - w, 4), round(-EDGE - depth - .03, 4), round(front - .012, 4)],
                     "max": [round(x + w, 4), round(-EDGE - .001, 4), round(top + BOTTLE_H + .02, 4)]},
            f"{prefix}_floor": {"min": [round(x - w, 4), round(-EDGE - depth, 4), round(front - .012, 4)],
                                "max": [round(x + w, 4), round(-EDGE, 4), round(float(top), 4)]}}


# One product per lane, as stocked; lane 4 holds the L1 target (澄棱记 乌龙 微糖) and lane 3 its
# lookalike (无糖), so a careless subject can confuse both the bottle and the lane.
LANE_SKUS = {1: "drink_v1_05", 2: "drink_v1_09", 3: "drink_v1_03", 4: "drink_v1_02", 5: "drink_v1_10",
             6: "drink_v1_07", 7: "drink_v1_12"}
L1_COUNTS = {1: 5, 2: 4, 3: 6, 4: 2, 5: 5, 6: 4, 7: 6}
STATES = [f"shelf_{i:02d}" for i in range(1, 11)]
FILL_STATES = STATES[:4]      # the fill-lane task has only four distinct arrangements


def work_lanes(counts, extra=None, skus=None):
    skus = {**LANE_SKUS, **(skus or {})}
    lanes = {(WORK_LEVEL, n): [skus[n]] * c for n, c in counts.items()}
    for n, skus in (extra or {}).items():
        lanes[WORK_LEVEL, n] = lanes.get((WORK_LEVEL, n), []) + skus
    return lanes


def stock_row(skus, key, slots=STOCK_XS, states=None):
    """Dynamic bottles for the stock shelf's front row with an explicit arrangement per initial state.

    `key(state_index, slot_of)` says which arrangements are acceptable for a state, so the thing
    that matters for the task cycles over the four slots (the target's slot, the odd bottle's slot,
    or the free slot). Arrangements never repeat: a seeded random permutation per state made two of
    ten states identical (review finding)."""
    from itertools import permutations

    seen, insts = {}, []
    for sku in skus:
        seen[sku] = seen.get(sku, 0) + 1
        insts.append(f"stock_{sku[-2:]}" + (f"_{'abc'[seen[sku] - 1]}" if skus.count(sku) > 1 else ""))
    stock = [(STOCK_LEVEL, x, 0, sku, inst) for x, sku, inst in zip(slots, skus, insts)]
    top = SHELF["shelf_heights_m"][STOCK_LEVEL]
    # Identical products are interchangeable: compare arrangements by which product is where.
    canonical = lambda p: tuple(sorted((slot, sku) for slot, sku in zip(p, skus)))
    used, poses = set(), {}
    for i, state in enumerate(states or STATES):
        perm = next(p for p in permutations(range(len(slots)), len(skus))
                    if canonical(p) not in used and key(i, dict(zip(insts, p))))
        used.add(canonical(perm))
        poses[state] = {inst: [*stock_pos(STOCK_LEVEL, slots[s])[:2], round(top + BOTTLE_H / 2 + .0005, 5), *yaw_q(90)]
                        for inst, s in zip(insts, perm)}
    return stock, {"states": poses}


def target_cycles(i, slot_of):
    return slot_of["stock_02"] == i % len(STOCK_XS)


def restock_config(**more):
    return {"restock": {"work_level": WORK_LEVEL, "target_lane": TARGET_LANE, "lane_x_m": lane_world_x(TARGET_LANE),
                        "lane_xs_m": [lane_world_x(n) for n in range(1, 8)],
                        "lane_back_z_m": BAY["shelf_back_heights_m"][WORK_LEVEL], "edge_m": EDGE,
                        "slope_deg": BAY["slope_deg"], "stock_top_m": SHELF["shelf_heights_m"][STOCK_LEVEL],
                        "stock_xs_m": STOCK_XS, **more}}


def all_lane_regions():
    regions, surfaces = {}, {}
    for n in range(1, 8):
        regions |= lane_regions(WORK_LEVEL, n, prefix=f"lane{n}")
        surfaces[f"lane{n}_floor"] = f"bay1_shelf_{WORK_LEVEL}"
    return regions, surfaces


def restock_l1():
    stock, layout = stock_row(["drink_v1_02", "drink_v1_05", "drink_v1_09", "drink_v1_10"], target_cycles)
    build_variant("restock", lanes=work_lanes(L1_COUNTS), stock=stock, layout=layout,
                  regions=lane_regions(WORK_LEVEL, TARGET_LANE),
                  surfaces={"lane_floor": f"bay1_shelf_{WORK_LEVEL}"}, extra=restock_config())


def lookalike_l2():
    # Two lookalike pairs share the front row: 微糖/无糖 (group A) and 黄桃/杏子 (group B).
    stock, layout = stock_row(["drink_v1_02", "drink_v1_03", "drink_v1_07", "drink_v1_08"], target_cycles)
    build_variant("lookalike", lanes=work_lanes(L1_COUNTS), stock=stock, layout=layout,
                  regions=lane_regions(WORK_LEVEL, TARGET_LANE),
                  surfaces={"lane_floor": f"bay1_shelf_{WORK_LEVEL}"}, extra=restock_config())


# Which lane is sold out in each initial state of the empty-lane task. Lane 4 (the requested
# drink's own lane, as its price tag says) is never the empty one: its bottles would then stand on
# the stock shelf and the requested drink would no longer be unique there.
EMPTY = [2, 6, 1, 5, 3, 7, 2, 6, 1, 5]


def empty_lane_l2():
    counts = {1: 5, 2: 4, 3: 6, 4: 4, 5: 5, 6: 4, 7: 6}
    lanes = work_lanes(counts)
    stock, layout = stock_row(["drink_v1_02", "drink_v1_05", "drink_v1_09", "drink_v1_10"], target_cycles)
    # In each state the sold-out lane's bottles stand as stock on the low shelf (0.56 m) instead.
    low = SHELF["shelf_heights_m"][1]
    states = {}
    for state, lane in zip(STATES, EMPTY):
        poses = {}
        for k in range(counts[lane]):
            x, y, _ = stock_pos(1, -.85 + k * .08)
            poses[f"l{WORK_LEVEL}_{lane}_{k}"] = [x, y, round(low + BOTTLE_H / 2 + .0005, 5), *yaw_q(90)]
        layout["states"][state].update(poses)
    regions, surfaces = all_lane_regions()
    build_variant("empty_lane", lanes=lanes, stock=stock, layout=layout, regions=regions, surfaces=surfaces,
                  extra=restock_config(empty_lane_by_state=dict(zip(STATES, EMPTY))))


def fill_lane_l3():
    # The three requested bottles are interchangeable, so the front row has only four distinct
    # arrangements (where the odd one stands): this task has four initial states, not ten. (Varying
    # lane 4's starting queue instead would park the requested drink elsewhere on the stock shelf
    # and make "the 3 bottles in the front row" ambiguous.)
    stock, layout = stock_row(["drink_v1_02", "drink_v1_02", "drink_v1_02", "drink_v1_10"],
                              lambda i, slot_of: slot_of["stock_10"] == i % len(STOCK_XS), states=FILL_STATES)
    build_variant("fill_lane", lanes=work_lanes(L1_COUNTS), stock=stock, layout=layout,
                  regions=lane_regions(WORK_LEVEL, TARGET_LANE),
                  surfaces={"lane_floor": f"bay1_shelf_{WORK_LEVEL}"}, extra=restock_config())


def misplaced_l4():
    # Lane 4 is full (9 bottles); the one at the loading end is another product. Three bottles share
    # the four front-row stock slots, so one slot is free for the return.
    counts = {**L1_COUNTS, 4: 8}
    lanes = work_lanes(counts, extra={4: ["drink_v1_09"]})
    # The free slot (where the wrong bottle goes back) cycles over the four slots.
    stock, layout = stock_row(["drink_v1_02", "drink_v1_05", "drink_v1_10"],
                              lambda i, slot_of: i % len(STOCK_XS) not in slot_of.values())
    top = SHELF["shelf_heights_m"][STOCK_LEVEL]
    regions = lane_regions(WORK_LEVEL, TARGET_LANE)
    regions["return"] = {"min": [round(STOCK_XS[0] - .06, 4), round(EDGE + .006, 4), round(top - .005, 4)],
                         "max": [round(STOCK_XS[-1] + .06, 4), round(EDGE + .11, 4), round(top + BOTTLE_H + .03, 4)]}
    regions["return_floor"] = {"min": regions["return"]["min"][:2] + [round(top - .012, 4)],
                               "max": regions["return"]["max"][:2] + [round(top, 4)]}
    build_variant("misplaced", lanes=lanes, stock=stock, layout=layout, regions=regions,
                  surfaces={"lane_floor": f"bay1_shelf_{WORK_LEVEL}", "return_floor": f"shelf1_shelf_{STOCK_LEVEL}"},
                  extra=restock_config(misplaced=f"l{WORK_LEVEL}_4_8"))


if __name__ == "__main__":
    restock_l1()
    lookalike_l2()
    empty_lane_l2()
    fill_lane_l3()
    misplaced_l4()
