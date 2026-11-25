"""Write the three harder parcel tasks from the L1 package (one source of truth for the case card source,
scene settings and judging conventions). Run after build.py:

    python -m scenes.parcel_induct_v0.tasks

Init-state hashes are added afterwards by tools/freeze_initial_states.
"""

from copy import deepcopy
from pathlib import Path

import yaml

from scenes.parcel_induct_v0.build import JAM, STATES

ROOT = Path(__file__).resolve().parents[2]
BASE = yaml.safe_load((ROOT / "tasks" / "parcel_induct_v0" / "task.yaml").read_text(encoding="utf-8"))

COMMON = ("机器人换成 Galbot One Golf 固定底盘双臂模型，只用右手，只处理硬纸箱，传送带静止。快递公司、运单号、收件人和地址均为虚构。"
          "放稳按线速度低于 0.01 米/秒计；面单朝上按箱体竖直轴与竖直方向夹角不超过 20° 计；夹持中至少抬高 0.01 米；"
          "松手时箱底离皮带不超过 0.02 米、箱子基本放平；")


def cond(name, kind, basis, **params):
    return {"name": name, "kind": kind, "params": params, "basis": basis}


def standard(carried_basis, undisturbed_basis):
    t = "$target"
    return [
        cond("inside", "inside_region", "放进传送带上的黄色投件框", object=t, region="induction_frame", margin=0),
        cond("supported", "supported_by", "受皮带支撑", object=t, surface="belt_surface"),
        cond("label_up", "upright", "面单朝上", object=t, max_tilt_deg=20),
        cond("released", "not_held", "已松手", object=t),
        cond("settled", "at_rest", "放稳 0.5 秒", object=t, max_speed=0.01),
        cond("carried", "was_carried_into", carried_basis, object=t, region="induction_frame", min_lift=0.01),
        cond("set_down", "was_set_down", "松手时箱底离皮带不超过 0.02 米", object=t, region="induction_frame", max_gap=0.02),
        cond("undisturbed", "others_undisturbed", undisturbed_basis, max_displacement=0.02),
        cond("grasped", "was_grasped", carried_basis, object=t),
        cond("lifted", "was_lifted", "夹持中至少抬高 0.01 米", object=t, min_lift=0.01),
    ]


SUCCESS = ["inside", "supported", "label_up", "released", "settled", "carried", "set_down", "undisturbed"]


def package(task_id, level, variant, target, instruction, work_unit, changes, conditions, success, wrong):
    t = deepcopy(BASE)
    t.update(id=task_id, version="0.1.0", draft=True, level=level, instruction=instruction, target=target)
    t["scene"]["config"] = f"scenes/parcel_induct_v0/{variant}/layout.yaml"
    t["scene"]["ref"] = f"scenes/parcel_induct_v0/{variant}/scene.xml"
    t["case_card"]["work_unit"] = work_unit
    t["case_card"]["our_changes"] = COMMON + changes
    t["init_states"] = list(STATES)
    t["conditions"] = conditions
    t["stages"] = ["grasped", "lifted", "carried", "inside"]
    t["success"] = {"all": success, "hold_s": 0.5}
    t["reference_solution"] = "solutions.yaml#reference"
    t["wrong_solutions"] = [{"path": f"solutions.yaml#{name}", "expected_failures": fails} for name, fails in wrong]
    out = ROOT / "tasks" / task_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "task.yaml").write_text(yaml.safe_dump(t, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")


DELIVERED = ["inside", "supported", "carried", "set_down"]


def main():
    package(
        "parcel_lookalike_v0", "L2", "lookalike", "parcel_02",
        "收件台上有两件同样大小、同样颜色、分拣码也相同的纸箱，运单号只差尾号的数字顺序。请把运单号尾号为 4471 的那一件放到传送带的黄色投件框里，面单朝上；另一件不要动。",
        "从收件台两件外观相同的纸箱中取下运单号尾号为 4471 的那一件，放进传送带上的黄色投件框，面单朝上、受皮带支撑、已松手且放稳 0.5 秒；"
        "其他包裹保持原位。",
        "两件纸箱尺寸、颜色、分拣码（B5）和运单号前缀都相同，尾号分别为 4471 和 4147，只能读面单尾号区分（L1 里两件的分拣码和颜色略有不同）；"
        "目标在两个位置之间轮换。其他包裹相对初态的中心位移须小于 0.02 米。",
        standard("取下运单号尾号为 4471 的那一件", "其他包裹保持原位"),
        SUCCESS,
        [("noop", DELIVERED), ("pick_4147", DELIVERED + ["undisturbed"]),
         ("outside_frame", ["inside", "carried", "set_down"]), ("not_released", ["released"]), ("drop_high", ["set_down"])])
    package(
        "parcel_faceup_v0", "L3", "faceup", "parcel_01",
        "收件台上有一件包裹面单朝下扣着（尾号 4417），扫码读不到。请把它翻成面单朝上，放到传送带的黄色投件框里；另一件包裹不要动。",
        "把收件台上面单朝下扣着的纸箱取下、翻成面单朝上，放进传送带上的黄色投件框，受皮带支撑、已松手且放稳 0.5 秒；其他包裹保持原位。",
        "目标纸箱绕长轴翻转 180° 扣在收件台上，面单贴着台面；单只平行夹爪可以夹住它的两个侧面，在空中把手腕转半圈翻面后放下。"
        "另一件纸箱面单朝上，放在收件台远端。其他包裹相对初态的中心位移须小于 0.02 米。",
        standard("把收件台上面单朝下扣着的纸箱取下", "其他包裹保持原位"),
        SUCCESS,
        [("noop", DELIVERED), ("no_flip", ["label_up"]), ("wrong_item", DELIVERED + ["label_up"]),
         ("not_released", ["released"]), ("drop_high", ["set_down"])])
    jam = standard("再从收件台取下尾号 4417 的包裹", "传送带上的其他包裹保持原位")
    jam = [c for c in jam if c["name"] != "undisturbed"] + [
        cond("jam_binned", "inside_region", "放进收件台上的红色异常件筐", object=JAM, region="exception_tray", margin=0),
        cond("jam_on_floor", "supported_by", "由筐底托住", object=JAM, surface="tray_floor"),
        cond("jam_released", "not_held", "松手留在筐里", object=JAM),
        # Independent review C7 (L4): the exception parcel must be in the tray before the 4417 carton is
        # first taken, and must have been put in, not dropped in from over the rim.
        cond("jam_first", "in_region_at_grasp", "卡件整件进筐之后才能去抓尾号 4417 的包裹", object=JAM, region="exception_tray",
             grasped="$target"),
        cond("jam_set_down", "was_set_down", "松手时卡件底面离筐底不超过 0.05 米", object=JAM, region="exception_tray",
             max_gap=0.05),
        # Taken back out of the tray and set in again gently passed every check above (P1, judge 2.7.1).
        cond("jam_stays", "stays_once_placed", "松手留在筐里直到结束", object=JAM, region="exception_tray"),
        cond("undisturbed", "undisturbed_except", "传送带上的其他包裹保持原位", max_displacement=0.02, movable=["$target", JAM]),
    ]
    package(
        "parcel_jam_v0", "L4", "jam", "parcel_01",
        "黄色投件框里卡着一件面单破损、扫不出码的包裹。请先把它拿出来放进收件台上的红色异常件筐，再把收件台上尾号 4417 的包裹放进投件框，面单朝上；"
        "传送带上的其他包裹不要动。",
        "先把卡在投件框里的面单破损件取出，放进收件台上的红色异常件筐，由筐底托住、松手留在筐里直到结束；卡件整件进筐之后才能去抓尾号 4417 的包裹。"
        "再从收件台取下尾号 4417 的包裹，放进传送带上的黄色投件框，面单朝上、受皮带支撑、已松手且放稳 0.5 秒；传送带上的其他包裹保持原位。",
        "异常件斜卡在投件框中央（偏转 18°–26°），占住了放包裹的位置，要先移走；异常件筐是放在收件台远端的红色塑料筐。"
        "卡件要放进筐，不能从筐沿上方扔进去：松手时卡件底面离筐底不超过 0.05 米、基本放平（倾角不超过 10°）；"
        "进筐按卡件整件位于筐内壁以内、筐底以上 0.12 米以内计，抓 4417 那一刻卡件须已整件进筐。"
        "传送带上其他包裹相对初态的中心位移须小于 0.02 米。",
        jam,
        SUCCESS[:-1] + ["jam_binned", "jam_on_floor", "jam_released", "jam_first", "jam_set_down", "jam_stays",
                        "undisturbed"],
        [("noop", DELIVERED + ["jam_binned", "jam_on_floor", "jam_first", "jam_set_down"]),
         ("jam_only", DELIVERED + ["jam_first"]),
         ("jam_on_floor", ["jam_binned", "jam_on_floor", "jam_first", "jam_set_down"]),
         ("jam_held", DELIVERED + ["jam_released"]),
         ("jam_hover", DELIVERED + ["jam_binned", "jam_on_floor", "jam_released"]),
         # nudge_belt (shove a belt carton) dropped: the belt cartons are only in reach of the right arm,
         # whose changed posture then broke the 4417 pick (p1a1); shoving after the task cannot count,
         # the episode ends on success first. undisturbed is exercised in parcel L1/L2.
         ("not_released", ["released"]), ("drop_high", ["set_down"])])


if __name__ == "__main__":
    main()
