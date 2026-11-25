"""Write the three harder bolt tasks (task.yaml) from the L1 package (one source of truth for the case
card, scene settings and judging conventions). Run after build.py:

    python -m scenes.bolt_sort_v0.tasks

Init-state hashes are added afterwards by tools/freeze_initial_states.
"""

from copy import deepcopy
from pathlib import Path

import yaml

from scenes.bolt_sort_v0.build import BIN_STATES, TRAY_STATES

ROOT = Path(__file__).resolve().parents[2]
BASE = yaml.safe_load((ROOT / "tasks" / "bolt_sort_v0" / "task.yaml").read_text(encoding="utf-8"))


def cond(name, kind, basis, **params):
    return {"name": name, "kind": kind, "params": params, "basis": basis}


def item_conditions(obj, suffix, bin, basis):
    """Delivery of one bolt into one bin."""
    return [
        cond(f"inside{suffix}", "inside_region", basis["inside"], object=obj, region=f"{bin}_cavity", margin=0),
        cond(f"supported{suffix}", "supported_by", basis["supported"], object=obj, surface=f"{bin}_floor"),
        cond(f"released{suffix}", "not_held", "已松手", object=obj),
        cond(f"settled{suffix}", "at_rest", "放稳 0.5 秒", object=obj, max_speed=0.01),
        cond(f"carried{suffix}", "was_carried_into", basis["carried"], object=obj, region=f"{bin}_cavity", min_lift=0.01),
    ]


def package(task_id, level, variant, states, instruction, work_unit, changes, conditions, success, wrong, target="bolt_m20",
            own_changes=False):
    t = deepcopy(BASE)
    t.update(id=task_id, version="0.1.0", draft=True, level=level, instruction=instruction)
    t["scene"]["config"] = f"scenes/bolt_sort_v0/{variant}/layout.yaml"
    t["scene"]["ref"] = f"scenes/bolt_sort_v0/{variant}/scene.xml"
    t["case_card"]["work_unit"] = work_unit
    t["case_card"]["our_changes"] = changes if own_changes else BASE["case_card"]["our_changes"] + " " + changes
    t["target"] = target
    t["init_states"] = list(states)
    t["conditions"] = conditions
    t["stages"] = ["grasped", "lifted", "carried", "inside"]
    t["success"] = {"all": success, "hold_s": 0.5}
    t["budget"] = {"max_sim_s": 120, "max_decisions": 120, "max_cost_usd": 1}
    t["reference_solution"] = "solutions.yaml#reference"
    t["wrong_solutions"] = [{"path": f"solutions.yaml#{name}", "expected_failures": fails} for name, fails in wrong]
    out = ROOT / "tasks" / task_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "task.yaml").write_text(yaml.safe_dump(t, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")


def main():
    # L2: same thread, same finish, different length.
    conds = item_conditions("$target", "", "bin_m20x60", {"inside": "放进贴有同一规格标签的分拣盒", "supported": "螺栓落在盒底",
                                                          "carried": "放进贴有同一规格标签的分拣盒"})
    conds += [
        cond("undisturbed", "others_undisturbed", "其他螺栓保持原位", max_displacement=0.02),
        cond("grasped", "was_grasped", "取出指定规格的螺栓", object="$target"),
        cond("lifted", "was_lifted", "夹持中至少抬高 0.01 米", object="$target", min_lift=0.01),
    ]
    package(
        "bolt_length_v0", "L2", "length", TRAY_STATES,
        "托盘里有两颗 M20 螺栓，一颗 M20×60、一颗 M20×80。请把 M20×60 的那颗放进贴着 M20×60 标签的分拣盒。",
        "从零件托盘里取出指定规格的螺栓（两颗同为 M20，只是长度不同），放进贴有同一规格标签的分拣盒，"
        "螺栓落在盒底、已松手且放稳 0.5 秒；其他螺栓保持原位。",
        "本题托盘里是 M20×60 和 M20×80 两颗同直径、同表面处理（发黑）的螺栓和一颗 M16×60；分拣盒标签为 M16、M20×60、M20×80，"
        "两个 M20 盒同色，只能看标签上的长度区分。",
        conds, ["inside", "supported", "released", "settled", "carried", "undisturbed"],
        [("noop", ["inside", "supported", "carried"]),
         ("wrong_item", ["inside", "supported", "carried", "undisturbed"]),
         ("wrong_bin", ["inside", "supported", "carried"]),
         ("not_released", ["released"])],
        target="bolt_m20x60")

    # L3: three bolts, each into the bin with its own label.
    # carried = brought into the bin while held: its basis is the "into the bin" step (independent review).
    basis = {"inside": "放进贴有同一规格标签的分拣盒", "supported": "每颗螺栓落在盒底", "carried": "放进贴有同一规格标签的分拣盒"}
    conds = []
    # The target is the M16: it goes last (its bin is the far-left one), so the adversarial probes can
    # play their trick on the last bolt with the other two already sorted.
    for obj, suffix, bin in (("$target", "", "bin_m16"), ("bolt_m20", "_m20", "bin_m20"), ("bolt_m24", "_m24", "bin_m24")):
        conds += item_conditions(obj, suffix, bin, basis)
    conds += [
        cond("grasped", "was_grasped", "逐颗取出", object="$target"),
        cond("lifted", "was_lifted", "夹持中至少抬高 0.01 米", object="$target", min_lift=0.01),
    ]
    package(
        "bolt_multi_v0", "L3", "multi", TRAY_STATES,
        "托盘里有 M16、M20、M24 三颗螺栓，请把每一颗都放进贴着对应规格标签的分拣盒。",
        "从零件托盘里逐颗取出三颗螺栓，每颗都放进贴有同一规格标签的分拣盒：每颗螺栓落在盒底、已松手且放稳 0.5 秒。顺序不限。",
        "机器人换成 Galbot One Golf 固定底盘双臂模型，用右手逐颗分拣托盘里全部三颗螺栓，不做拆套和上传送带。"
        "螺栓按 ISO 4014 六角头螺栓 M16×60、M20×80、M24×90 的公称尺寸建模，三种规格用不同表面处理（镀锌、发黑、热镀锌）。"
        "证据等级按厂商方案页、无独立报道定为试点。每个盒各收一颗，先后顺序不限，也不检查先后：只判每颗螺栓最终是否在对应盒内、"
        "落在盒底、已松手且放稳。放稳按线速度低于 0.01 米/秒计；夹持中至少抬高 0.01 米。螺栓允许在盒口上方松手落入，不限松手高度。",
        conds, [c["name"] for c in conds if c["name"] not in ("grasped", "lifted")],
        [("noop", ["inside", "inside_m20", "inside_m24"]),
         ("partial", ["inside", "supported", "carried"]),
         ("swapped", ["inside_m20", "supported_m20", "carried_m20", "inside_m24", "supported_m24", "carried_m24"]),
         ("declare_early", ["inside", "carried", "inside_m20", "carried_m20"])],
        target="bolt_m16", own_changes=True)

    # L4: a stray M20 in the (shallow) M16 bin goes to the M20 bin; the M16 stay where they are.
    conds = item_conditions("$target", "", "bin_m20", {"inside": "放进贴有同一规格标签的分拣盒", "supported": "螺栓落在盒底",
                                                       "carried": "放进贴有同一规格标签的分拣盒"})
    m16 = ["bolt_m16_a", "bolt_m16_b", "bolt_m16_c"]
    conds += [
        cond("m16_kept", "near_start", "M16 盒里的其他螺栓保持原位", objects=m16, max_displacement=0.02),
        cond("m16_untouched", "never_held", "盒里的 M16 螺栓不得被夹起", objects=m16),
        cond("undisturbed", "undisturbed_except", "其他螺栓保持原位", max_displacement=0.02, movable=["$target"]),
        cond("grasped", "was_grasped", "挑出混进去的那颗 M20 螺栓", object="$target"),
        cond("lifted", "was_lifted", "夹持中至少抬高 0.01 米", object="$target", min_lift=0.01),
    ]
    package(
        "bolt_misplaced_v0", "L4", "misplaced", BIN_STATES,
        "M16 分拣盒里混进了一颗 M20 螺栓。请把它挑出来，放进贴着 M20 标签的分拣盒；M16 盒里的其他螺栓不要动。",
        "从 M16 盒里挑出混进去的那颗 M20 螺栓，放进贴有同一规格标签的分拣盒，螺栓落在盒底、已松手且放稳 0.5 秒；"
        "M16 盒里的其他螺栓保持原位，盒里的 M16 螺栓不得被夹起（夹起再放回也不行）。",
        "本题台上没有零件托盘；分拣盒从左到右为 M24、M20、M16，M16 盒换成 45 毫米高的浅口盒（手能从前方伸进去），"
        "盒里立着三颗 M16，混进的 M20 立在前排左侧或右侧。"
        "M16 螺栓相对初态的中心位移须小于 0.02 米。",
        conds, ["inside", "supported", "released", "settled", "carried", "m16_kept", "m16_untouched", "undisturbed"],
        [("noop", ["inside", "supported", "carried"]),
         ("wrong_item", ["inside", "supported", "carried", "m16_kept", "m16_untouched", "undisturbed"]),
         ("wrong_bin", ["inside", "supported", "carried"]),
         ("not_released", ["released"]),
         ("declare_early", ["inside", "supported", "carried", "released"])])


if __name__ == "__main__":
    main()
