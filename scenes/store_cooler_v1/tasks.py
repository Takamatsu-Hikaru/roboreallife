"""Write the four harder store tasks from the L1 package (one source of truth for the case card,
scene settings and judging conventions). Run after build.py:

    python -m scenes.store_cooler_v1.tasks

Init-state hashes are added afterwards by tools/freeze_initial_states.
"""

from copy import deepcopy
from pathlib import Path

import yaml

from scenes.store_cooler_v1.build import EMPTY, FILL_STATES, STATES, WORK_LEVEL

ROOT = Path(__file__).resolve().parents[2]
BASE = yaml.safe_load((ROOT / "tasks" / "store_restock_v1" / "task.yaml").read_text(encoding="utf-8"))
NAME = "「澄棱记 焙香乌龙 微糖」"


def package(task_id, level, variant, instruction, changes, conditions, success, wrong, *, target="stock_02",
            stages=None, bindings=None, budget=None, work_unit=None, states=STATES):
    t = deepcopy(BASE)
    t.update(id=task_id, version="0.1.0", draft=True, level=level, instruction=instruction, target=target)
    t["scene"]["config"] = f"scenes/store_cooler_v1/{variant}/layout.yaml"
    t["scene"]["ref"] = f"scenes/store_cooler_v1/{variant}/scene.xml"
    t["case_card"]["our_changes"] = BASE["case_card"]["our_changes"] + " " + changes
    if work_unit:
        t["case_card"]["work_unit"] = work_unit
    t["init_states"] = [{"id": s, **({"bind": bindings[s]} if bindings else {})} for s in states]
    t["conditions"] = conditions
    t["success"] = {"all": success, "hold_s": 0.5}
    t["stages"] = stages or []
    if budget:
        t["budget"] = budget
    t["reference_solution"] = "solutions.yaml#reference"
    t["wrong_solutions"] = [{"path": f"solutions.yaml#{name}", "expected_failures": fails} for name, fails in wrong]
    out = ROOT / "tasks" / task_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "task.yaml").write_text(yaml.safe_dump(t, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")


def single(obj="$target", region="lane", floor="lane_floor", prefix="", lane_basis=None):
    """The L1 conditions for one bottle (names prefixed for multi-bottle tasks)."""
    c = {row["name"]: deepcopy(row) for row in BASE["conditions"]}
    rows = []
    for name in ("inside", "supported", "upright", "released", "settled", "carried", "grasped", "lifted"):
        row = c[name]
        if name == "inside" and lane_basis:
            row["basis"] = lane_basis
        row["name"] = prefix + name
        row["params"] = {**row["params"], **({"object": obj} if "object" in row["params"] else {})}
        if "region" in row["params"]:
            row["params"]["region"] = region
        if "surface" in row["params"]:
            row["params"]["surface"] = floor
        rows.append(row)
    return rows


UNDISTURBED = next(row for row in BASE["conditions"] if row["name"] == "undisturbed")
CORE = ["inside", "supported", "upright", "released", "settled", "carried"]


def main():
    package("store_lookalike_v1", "L2", "lookalike",
            f"请从库存架上取一瓶{NAME}，补进卖场侧第 4 号货道（货道号码印在层板后端的黄色标签上）。",
            "库存架前排混放两组外观相近的饮料（同品牌同瓶型、只差糖度字样或口味），相邻的 3 号货道是无糖款。",
            single() + [UNDISTURBED], CORE + ["undisturbed"],
            [("noop", ["inside", "supported", "carried"]),
             ("lookalike", ["inside", "supported", "carried", "undisturbed"]),
             ("lookalike_lane", ["inside", "supported", "carried"])],
            stages=["grasped", "lifted", "carried", "inside"])

    bindings = {s: {"lane": f"lane{n}", "lane_floor": f"lane{n}_floor"} for s, n in zip(STATES, EMPTY)}
    package("store_empty_lane_v1", "L2", "empty_lane",
            f"请从库存架上取一瓶{NAME}，补进卖场侧这一层已经卖空的那条货道。",
            "这一层 7 条货道里每个初态恰好有一条是空的（1–3、5–7 号轮换；4 号是题面这款饮料自己的货道，不会卖空），卖空那一道的饮料作为库存放在低层库存架上；判定区域随初态绑定到空的那一道。",
            single(region="$lane", floor="$lane_floor", lane_basis="补进这一层已经卖空的那条货道") + [UNDISTURBED],
            CORE + ["undisturbed"],
            [("noop", ["inside", "supported", "carried"]),
             ("stocked_lane", ["inside", "supported", "carried"])],
            stages=["grasped", "lifted", "carried", "inside"], bindings=bindings,
            work_unit="从库存架取下指定饮料，补进这一层已经卖空的那条货道，瓶子直立、受层板支撑、已松手且放稳 0.5 秒；货道里原有的饮料和库存架上的其他饮料保持原位。")

    bottles = ["stock_02_a", "stock_02_b", "stock_02_c"]
    rows, success = [], []
    for k, b in enumerate(bottles):
        p = f"b{k + 1}_"
        rows += single(obj=b, prefix=p)
        success += [p + n for n in CORE]
    rows.append({"name": "undisturbed", "kind": "undisturbed_except",
                 "params": {"max_displacement": 0.02, "movable": bottles}, "basis": UNDISTURBED["basis"]})
    package("store_fill_lane_v1", "L3", "fill_lane",
            f"请把库存架前排的 3 瓶{NAME}全部补进卖场侧第 4 号货道。",
            "库存架前排有 3 瓶同款和 1 瓶别的饮料，3 瓶都要补进同一条货道，后放的瓶子顶住前一瓶；每瓶单独判定，另报放好了几瓶（b1/b2/b3 的 inside 时间线）。",
            rows, success + ["undisturbed"],
            [("noop", ["b1_inside", "b2_inside", "b3_inside"]),
             ("two_only", ["b3_inside", "b3_carried"]),
             ("mixed", ["b3_inside", "b3_carried", "undisturbed"])],
            target="stock_02_a", budget={"max_sim_s": 240, "max_decisions": 260, "max_cost_usd": 2}, states=FILL_STATES,
            work_unit="从库存架取下指定饮料，3 瓶都补进指定号码的货道，每一瓶都瓶子直立、受层板支撑、已松手且放稳 0.5 秒；货道里原有的饮料和库存架上的其他饮料保持原位。")

    m = f"l{WORK_LEVEL}_4_8"
    QUEUE = [f"l{WORK_LEVEL}_4_{k}" for k in range(8)]
    rows = single()
    rows += [{"name": "returned", "kind": "inside_region", "params": {"object": m, "region": "return", "margin": 0},
              "basis": "放回库存架前排的空位"},
             {"name": "returned_on_shelf", "kind": "supported_by", "params": {"object": m, "surface": "return_floor"},
              "basis": "放回库存架前排的空位"},
             {"name": "returned_upright", "kind": "upright", "params": {"object": m, "max_tilt_deg": 15}, "basis": "瓶子直立"},
             {"name": "returned_released", "kind": "not_held", "params": {"object": m}, "basis": "已松手"},
             # Lane 4's own queue compacts by up to ~25 mm once its last bottle is taken out and a new
             # one slides in (a gravity lane at work, store_misplaced_v1_ref2): it gets a 5 cm bound of
             # its own (exempting it entirely let a subject knock it over unseen, review finding);
             # every other lane and the stock shelf keep the 2 cm bound.
             {"name": "undisturbed", "kind": "undisturbed_except",
              "params": {"max_displacement": 0.02, "movable": ["$target", m] + QUEUE}, "basis": UNDISTURBED["basis"]},
             {"name": "queue_kept", "kind": "kept_near",
              "params": {"max_displacement": 0.05, "objects": QUEUE}, "basis": UNDISTURBED["basis"]}]
    package("store_misplaced_v1", "L4", "misplaced",
            f"4 号货道最靠走道的一瓶放错了，不是这一道的饮料。请先把它取出来，直立放回库存架前排的空位，再从库存架上取一瓶{NAME}补进 4 号货道。",
            "4 号货道装满 9 瓶，最靠走道的一瓶是别的饮料（各初态相同）；库存架前排 4 个位置里有 1 个空位，空位和其他瓶的位置随初态变化。异常的正确处理写在题面里。4 号道自己的队列在换瓶后会压紧，允许它移动不超过 5 厘米，其他饮料仍须小于 2 厘米。",
            rows, CORE + ["returned", "returned_on_shelf", "returned_upright", "returned_released", "undisturbed", "queue_kept"],
            [("noop", ["inside", "carried", "returned"]),
             # Shoving the bottle into the full lane pushes the whole queue forward (> 5 cm) and the
             # bottle does end up inside (final run): caught by returned and queue_kept, not by inside.
             ("skip_return", ["returned", "returned_on_shelf", "queue_kept"]),
             ("return_to_lane", ["returned", "returned_on_shelf"])],
            budget={"max_sim_s": 180, "max_decisions": 200, "max_cost_usd": 1.5},
            work_unit="先把放错的饮料取出，放回库存架前排的空位，瓶子直立、已松手；再从库存架取下指定饮料，补进指定号码的货道，瓶子直立、受层板支撑、已松手且放稳 0.5 秒；货道里原有的饮料和库存架上的其他饮料保持原位。")


if __name__ == "__main__":
    main()
