"""Write the three harder warehouse tasks from the L1 package (one source of truth for the case card,
scene settings and judging conventions). Run after build.py:

    python -m scenes.warehouse_v0.tasks

Init-state hashes are added afterwards by tools/freeze_initial_states.
"""

from copy import deepcopy
from pathlib import Path

import yaml

from scenes.warehouse_v0.build import BLOCKED, STATES

ROOT = Path(__file__).resolve().parents[2]
BASE = yaml.safe_load((ROOT / "tasks" / "warehouse_tote_v0" / "task.yaml").read_text(encoding="utf-8"))


def cond(name, kind, basis, **params):
    return {"name": name, "kind": kind, "params": params, "basis": basis}


def standard(region, surface, undisturbed_basis):
    t = "$target"
    # carried = brought into the zone while held, so its basis is the "turn and put it on" step, not
    # "lift with both hands" (independent review: the basis described a different check).
    place_basis = "转身放到输送线入口" if region != "$dest" else "转身放到去处"
    return [
        cond("inside", "inside_region", "放到输送线入口" if region != "$dest" else "放到去处", object=t, region=region, margin=0),
        cond("supported", "supported_by", "受辊面支撑" if surface == "conveyor_rollers" else "受台面支撑", object=t, surface=surface),
        cond("released", "not_held", "已松手", object=t),
        cond("settled", "at_rest", "放稳 0.5 秒", object=t, max_speed=0.01),
        cond("level", "upright", "箱子放平", object=t, max_tilt_deg=5),
        cond("carried", "was_carried_into", place_basis, object=t, region=region, min_lift=0.03),
        cond("set_down", "was_set_down", "放平后松手", object=t, region=region, max_gap=0.02),
        cond("undisturbed", "others_undisturbed", undisturbed_basis, max_displacement=0.02),
        cond("grasped", "was_grasped", "双手抬起 AMR 顶层的周转箱", object=t),
        cond("lifted", "was_lifted", "夹持中至少抬高 0.03 米", object=t, min_lift=0.03),
        cond("two_hands", "lifted_by_hands", "双手抬起 AMR 顶层的周转箱", object=t, hands=2, min_lift=0.03),
    ]


SUCCESS = ["inside", "supported", "released", "settled", "level", "carried", "set_down", "two_hands", "undisturbed"]
EXTRA_SUCCESS = {"warehouse_queue_v0": ["queue_untouched"],
                 "warehouse_crowded_v0": ["pushed_on", "pushed_level", "pushed_low", "pushed_straight", "pushed_released",
                                          "cleared_first"]}
GENERIC_WRONG = [
    ("noop", ["inside", "supported", "carried", "set_down"]),
    ("not_released", ["released", "set_down"]),
    ("back_on_amr", ["inside", "supported", "carried", "set_down"]),
    ("drop_high", ["set_down"]),
    ("declare_early", ["inside", "supported", "carried", "set_down", "released"]),
]
# Coverage (P1): a one-hand lift for two_hands (the shove of the lower-deck tote for undisturbed is a
# probe pinned to amr_01, solutions.yaml#knock_lower).
ONE_HAND = ("one_hand", ["two_hands"])


def package(task_id, level, variant, instruction, work_unit, changes, conditions, wrong, bindings=None):
    t = deepcopy(BASE)
    t.update(id=task_id, version="0.1.0", draft=True, level=level, instruction=instruction)
    t["scene"]["config"] = f"scenes/warehouse_v0/{variant}/layout.yaml"
    t["scene"]["ref"] = f"scenes/warehouse_v0/{variant}/scene.xml"
    t["case_card"]["work_unit"] = work_unit
    base = BASE["case_card"]["our_changes"]
    if task_id == "warehouse_branch_v0":       # L1's card says there is no staging branch (Codex C6-08)
        base = base.replace("辊筒不转动，没有暂存分支。", "辊筒不转动。")
    # Say exactly what the judge checks about the two hands and the release (Codex C6-04).
    hands = ("“双手抬起”指抬升阶段两手同时夹持、抬高至少 0.03 米，之后不再要求双手；"
             "松手时箱底倾斜不超过 10 度，最终放平不超过 5 度。")
    t["case_card"]["our_changes"] = base + " " + changes + " " + hands
    t["init_states"] = [{"id": s, **({"bind": bindings[s]} if bindings else {})} for s in STATES]
    t["conditions"] = conditions
    t["stages"] = ["grasped", "lifted", "carried", "inside"]
    t["success"] = {"all": SUCCESS + EXTRA_SUCCESS.get(task_id, []), "hold_s": 0.5}
    t["reference_solution"] = "solutions.yaml#reference"
    t["wrong_solutions"] = [{"path": f"solutions.yaml#{name}", "expected_failures": fails} for name, fails in wrong]
    out = ROOT / "tasks" / task_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "task.yaml").write_text(yaml.safe_dump(t, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")


def main():
    package(
        "warehouse_queue_v0", "L2", "queue",
        "请用双手把 AMR 顶层的周转箱放到右侧输送线入口段的空位上，放平后松手；不要碰到线上已经在等的箱子，AMR 下层的箱子也不要动。",
        "双手抬起 AMR 顶层的周转箱，转身放到输送线入口段的空位，箱子放平、受辊面支撑、已松手且放稳 0.5 秒。"
        "输送线上已在等待的周转箱和 AMR 下层的周转箱保持原位。",
        "输送线上已有一个周转箱在等（离空位的远边约 6 厘米），新箱只能放进它前面的空位；"
        "全程机器人和新箱都不得碰到等待的箱子。",
        standard("inlet_free", "conveyor_rollers", "输送线上已在等待的周转箱和 AMR 下层的周转箱保持原位") + [
            # A 2 cm displacement limit let a real bump pass (Codex review C6-01).
            cond("queue_untouched", "never_touched", "不要碰到线上已经在等的箱子", object="tote_b",
                 by=["robot", "$target"]),
        ],
        # shove_queue (push the new tote into the waiting one) is withheld: in v11 its hands never touched
        # either tote although no action was rejected; to be investigated with hand poses in the trace.
        GENERIC_WRONG + [ONE_HAND])
    crowded = standard("conveyor_inlet", "conveyor_rollers", "AMR 下层的周转箱保持原位")
    crowded = [c for c in crowded if c["name"] != "undisturbed"] + [
        cond("pushed_on", "inside_region", "推到下游", object="tote_b", region="conveyor_downstream", margin=0),
        cond("pushed_level", "upright", "仍平放在辊面上", object="tote_b", max_tilt_deg=5),
        # Pushed along the rollers, not lifted over or slewed round, and before the new tote is taken
        # (Codex review C6-02: a lift-and-place, a 49 deg yaw and a late clear all passed).
        cond("pushed_low", "max_rise", "全程抬起不超过 1 厘米", object="tote_b", limit=0.01),
        cond("pushed_straight", "yaw_near_start", "最终转向不超过 10 度", object="tote_b", max_deg=10),
        # Codex C6 follow-up: B could end still held 5 mm above the rollers and pass.
        cond("pushed_released", "not_held", "被推的箱子最终已松开", object="tote_b"),
        cond("cleared_first", "in_region_at_grasp", "在夹起新箱之前已整箱进入下游段", object="tote_b",
             region="conveyor_downstream", grasped="$target"),
        cond("undisturbed", "undisturbed_except", "AMR 下层的周转箱保持原位", max_displacement=0.02,
             movable=["$target", "tote_b"]),
    ]
    package(
        "warehouse_crowded_v0", "L3", "crowded",
        "请用双手把 AMR 顶层的周转箱搬到右侧输送线的入口段，放平后松手。入口段被线上一个箱子占了一半，先把它沿输送线推到下游腾出位置；AMR 下层的箱子不要动。",
        "先把占住输送线入口的周转箱推到下游、让它仍平放在辊面上，再双手抬起 AMR 顶层的周转箱，转身放到输送线入口，"
        "箱子放平、受辊面支撑、已松手且放稳 0.5 秒。AMR 下层的周转箱保持原位。",
        "输送线上一个周转箱停在入口段中间，挡住一半放置位，需要先推开："
        "被推的箱子须沿辊面推走，全程抬起不超过 1 厘米、最终转向不超过 10 度，且在夹起新箱之前已整箱进入下游段；"
        "被推的箱子最终已松开。",
        crowded,
        GENERIC_WRONG + [("skip_push", ["pushed_on"]), ONE_HAND])
    bindings = {s: ({"dest": "staging_top", "surf": "staging_surface"} if s in BLOCKED
                    else {"dest": "conveyor_inlet", "surf": "conveyor_rollers"}) for s in STATES}
    branch = standard("$dest", "$surf", "输送线上的周转箱和 AMR 下层的周转箱保持原位")
    package(
        "warehouse_branch_v0", "L4", "branch",
        "请用双手把 AMR 顶层的周转箱送走：输送线入口段空着就放到入口段；入口被箱子占住了，就码到左侧的暂存台上。放平后松手，其他箱子不要动。",
        "双手抬起 AMR 顶层的周转箱，转身放到去处：输送线入口空着就放到入口段，入口被占住就放到左侧暂存台。"
        "箱子放平、受辊面支撑或受台面支撑、已松手且放稳 0.5 秒。输送线上的周转箱和 AMR 下层的周转箱保持原位。",
        "一半初态里输送线入口被另一个周转箱占住，按部署原文的暂存分支码到左侧暂存台（台面与 AMR 顶层同高）。",
        branch,
        GENERIC_WRONG + [ONE_HAND],   # always_conveyor / always_stage are probes pinned to a state (solutions.yaml)
        bindings)


if __name__ == "__main__":
    main()
