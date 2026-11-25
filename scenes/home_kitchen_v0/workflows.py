"""Build household workflows on the breakfast kitchen's shared materials and cabinetry."""

from math import atan2, cos, sin
from xml.etree import ElementTree as ET

import yaml

from assets.build.common import nums
from .build import HERE, TOP, CUP_HEIGHT, CUP_RADIUS, box, cylinder, material

ROOT = HERE.parents[1]
CUPS = ("sea_cup", "ochre_cup", "cream_cup")
SOURCE = ((.49, -.095), (.49, -.020), (.49, .055))
DEST = ((.65, -.118), (.65, 0.), (.65, .118))
DEST_TOP = .912
PACK = "home_pack_drinks_v0"
RESET = "home_reset_counter_v0"

# Indexed independently of the two routes. Initial observations do not contain these identifiers.
PACK_STATES = {"case_a": (-1, 0), "case_b": (1, 1), "case_c": (1, 0), "case_d": (-1, 1)}
RESET_STATES = {"case_a": 0, "case_b": 1}


def at(x, y, z, quat=(1., 0., 0., 0.)):
    return [float(x), float(y), float(z), *quat]


def cup_setup(asset, world):
    world.remove(world.find("body[@name='travel_cup']"))
    for mesh in asset.findall("mesh"):
        if mesh.get("name", "").startswith("cup_"):
            asset.remove(mesh)
    for i, (key, xy, color) in enumerate(zip(CUPS, SOURCE, ((.16, .4, .46), (.63, .37, .13), (.78, .76, .68)))):
        material(asset, key, color, .38)
        body = ET.SubElement(world, "body", name=key, pos=nums((*xy, TOP + CUP_HEIGHT/2)))
        ET.SubElement(body, "freejoint", name=f"{key}_free")
        ET.SubElement(body, "geom", name=f"{key}_contact", type="box",
                      size=nums((CUP_RADIUS, CUP_RADIUS, CUP_HEIGHT/2)), group="3",
                      mass=".095", friction=".60 .01 .0001", condim="4", rgba="0 0 0 0")
        for suffix, z, half_z, surface in (("painted", -.006, .04, key), ("lid", .04, .006, "cup_steel")):
            ET.SubElement(body, "geom", name=f"{key}_{suffix}", type="box", pos=nums((0, 0, z)),
                          size=nums((CUP_RADIUS, CUP_RADIUS, half_z)), material=surface, density="0",
                          contype="0", conaffinity="0")
        x, y = DEST[i]
        box(world, f"tray_{i}", (x, y, (TOP+DEST_TOP)/2), (.067, .044, (DEST_TOP-TOP)/2), "mat", collision=True)
        # One, two, or three tick marks read as the labelled tray slots without lying in the grasp corridor.
        for tick in range(i + 1):
            box(world, f"tray_tick_{i}_{tick}", (x + .053, y + (tick - i/2)*.010, DEST_TOP+.0002),
                (.005, .002, .0002), "glaze")


def cue_body(world, name, color, *, flat):
    # Taped notes are moved only by layout at reset. Their weight is counterbalanced and they never collide.
    body = ET.SubElement(world, "body", name=name, pos="0 0 -2", gravcomp="1")
    ET.SubElement(body, "freejoint", name=f"free_{name}")
    ET.SubElement(body, "inertial", pos="0 0 0", mass=".002", diaginertia="1e-6 1e-6 1e-6")
    if flat:
        cylinder(body, name + "_face", (0, 0, 0), .013, .00015, color)
    else:
        box(body, name + "_face", (-.011, 0, 0), (.001, .051, .070), color)


def card_pose(side):
    x, y, z = .64, side * .63, 1.037
    half_yaw = atan2(y, x - .13)/2
    return (x, y, z), (cos(half_yaw), 0., 0., sin(half_yaw))


def card_clip(world, side):
    position, rotation = card_pose(side)
    box(world, f"note_pedestal_{side}", (*position[:2], .47), (.060, .063, .47), "oak_trim")
    frame = ET.SubElement(world, "frame", pos=nums(position), quat=nums(rotation))
    box(frame, f"note_clip_{side}", (0, 0, 0), (.008, .062, .081), "mat")
    box(frame, f"note_clip_lip_{side}", (-.016, 0, -.074), (.013, .059, .009), "brass")


def build_scene(task_id):
    layout = yaml.safe_load((HERE / "layout.yaml").read_text(encoding="utf-8"))
    scene = ET.parse(HERE / "scene.xml")
    scene.getroot().set("model", task_id)
    asset = scene.find("asset")
    world = scene.find("worldbody")
    for node in list(world):
        if node.get("name", "").startswith(("drying_mat", "breakfast_plate", "folded_linen", "linen_stripe")):
            world.remove(node)
    cup_setup(asset, world)
    for i, color in enumerate(((.95, .035, .54), (.060, .91, .015))):
        tag = f"note_{i}"
        material(asset, tag, color, .73, emission=.30)
        cue_body(world, f"clue_{i}", tag, flat=task_id == RESET)
    if task_id == PACK:
        for side in (-1, 1):
            card_clip(world, side)

    poses = {}
    bindings = {}
    for state, entry in (PACK_STATES if task_id == PACK else RESET_STATES).items():
        assignment = {}
        if task_id == PACK:
            side, route = entry
            position, rotation = card_pose(side)
            cup_order = (0, 1, 2) if route == 0 else (1, 2, 0)
        else:
            route = entry
            position = (*SOURCE[2], TOP + .00065)
            rotation = (1., 0., 0., 0.)
            cup_order = (0, 1, 2) if route == 0 else (1, 0, 2)
        for i, cup in enumerate(cup_order):
            assignment[f"cup_{cup}_dest"] = f"tray_{i}"
            assignment[f"cup_{cup}_support"] = f"tray_{i}_support"
            assignment[f"tray_{i}_object"] = CUPS[cup]
        bindings[state] = assignment
        poses[state] = {**{cup: at(*xy, TOP + CUP_HEIGHT/2) for cup, xy in zip(CUPS, SOURCE)},
                        **{f"clue_{i}": at(*position, rotation) if i == route else at(0, 0, -2) for i in (0, 1)}}
    layout.update(
        layout={"states": poses},
        objects=[dict(name=key, half_extents=[CUP_RADIUS, CUP_RADIUS, CUP_HEIGHT/2]) for key in CUPS],
        regions={
            f"tray_{i}{suffix}": dict(min=[x-.066, y-.044, DEST_TOP-.002], max=[x+.066, y+.044, top])
            for i, (x, y) in enumerate(DEST) for suffix, top in (("", DEST_TOP+.13), ("_support", DEST_TOP))
        },
        surfaces={f"tray_{i}_support": f"tray_{i}" for i in range(len(CUPS))},
    )
    ET.indent(scene)
    scene.write(HERE / f"{task_id}.xml", encoding="unicode")
    (HERE / f"{task_id}.yaml").write_text(yaml.safe_dump(layout, sort_keys=False), encoding="utf-8")
    return bindings


def task_package(task_id, bindings):
    pack = task_id == PACK
    instruction = (
        "查看岛台两侧的便笺夹，找到有色便笺，将三盒茶罐依次放到托盘 1、2、3 号位。"
        "洋红便笺要求青罐、橙罐、白罐。青绿便笺要求橙罐、白罐、青罐。" if pack else
        "先将白罐放到托盘 3 号位，再查看它原处露出的色记。"
        "若是洋红，将青罐和橙罐依次放到 1、2 号位。若是青绿，交换青罐和橙罐的归位。"
    )
    basis = "每盒从台面夹起、直立放稳在对应的托盘位置，松手。"
    conditions = []
    for i, key in enumerate(CUPS):
        dest = f"$cup_{i}_dest"
        for name, kind, params, quote in (
            ("lift", "was_lifted", {"min_lift": .035}, "从台面夹起"),
            ("place", "inside_region", {"region": dest, "margin": 0}, "在对应的托盘位置"),
            ("support", "supported_by", {"surface": f"$cup_{i}_support"}, "在对应的托盘位置"),
            ("upright", "upright", {"max_tilt_deg": 8}, "直立"),
            ("release", "not_held", {}, "松手"),
            ("settle", "at_rest", {"max_speed": .01}, "放稳"),
        ):
            conditions.append(dict(name=f"{name}_{i}", kind=kind, params={"object": key, **params}, basis=quote))
    order = (0, 1, 2) if pack else (2, 0, 1)
    supports = [f"tray_{i}_support" for i in order]
    objects = [f"$tray_{i}_object" for i in order]
    conditions.append(dict(name="sequence", kind="placed_in_order",
                           params=dict(objects=objects, surfaces=supports),
                           basis="按指定顺序放稳"))
    required = [c["name"] for c in conditions]
    for i, (obj, surface) in enumerate(zip(objects, supports)):
        conditions.append(dict(name=f"checkpoint_{i}", kind="placed_in_order",
                               params=dict(objects=[obj], surfaces=[surface]), basis="放稳"))
    data = dict(
        id=task_id, version="0.1.0", draft=True, track="household",
        case_card=dict(
            source=dict(company="Stanford Vision and Learning Lab", product="BEHAVIOR household demonstrations",
                        url="https://behavior.stanford.edu/challenge/tasks/index.html", date="2026"),
            evidence_level="demo", real_action="家庭厨房的餐具准备与收台面是连续取放流程。",
            work_unit=instruction + basis + "按指定顺序放稳。",
            our_changes="使用固定底座测试多次取放和线索获取。场景用便笺或罐底色记提供路由。",
        ),
        instruction=instruction,
        scene=dict(config=f"scenes/home_kitchen_v0/{task_id}.yaml", ref=f"scenes/home_kitchen_v0/{task_id}.xml",
                   robot="assets/robots/galbot_one_golf/robot.yaml", manifest="init_states.json",
                   settle_steps=250, control_period_s=.02, render_mode="fast",
                   cameras={"head": dict(width=640, height=480), "right_wrist": dict(width=320, height=240)}),
        init_states=[dict(id=state, bind=bind) for state, bind in bindings.items()],
        target=CUPS[0], conditions=conditions, stages=[f"checkpoint_{i}" for i in range(len(CUPS))],
        success={"all": required, "hold_s": .5},
        control_modes=["ee_position", "joint_position"],
        budget=dict(max_sim_s=65, max_decisions=125, max_cost_usd=1),
        reference_solution="solutions.yaml#reference",
        wrong_solutions=[dict(path="solutions.yaml#noop", expected_failures=["place_0", "place_1", "place_2"])],
    )
    out = ROOT / "tasks" / task_id
    out.mkdir(exist_ok=True, parents=True)
    (out / "task.yaml").write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


if __name__ == "__main__":
    for workflow in (PACK, RESET):
        task_package(workflow, build_scene(workflow))
