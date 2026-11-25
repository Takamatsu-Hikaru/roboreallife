"""Trajectory witnesses (rrl.admission.kit and the bolt checks of tasks/bolt_sort_v0/witnesses.py)."""

from rrl.admission.kit import releases, require
from tasks.bolt_sort_v0.witnesses import bolt_measure, landed_unsettled, moved_into

CAV = {"region": "bin_m16_cavity"}


def late_release(size):
    return landed_unsettled(f"bolt_{size}", f"bin_{size}_cavity", f"bin_{size}_floor", limit="max_sim_s")


def regrasped_on_floor(size):
    obj, floor = f"bolt_{size}", f"bin_{size}_floor"
    contact = sorted((obj, floor))

    def check(task, trace, verdict):
        done, last = trace.decisions[-1], trace.frames[-1]
        require(done["subject_done"] and obj in last["holding"] and contact in last["contacts"],
                f"{obj} did not end with a declaration, held on {floor}")
        let_go = releases(trace, obj)
        require(let_go, f"{obj} was never released")
        release = let_go[-1]
        regrasp = next(f for f in trace.frames[release["index"]:] if obj in f["holding"])
        require(regrasp["sim_time"] - release["sim_time"] >= .1, f"{obj} did not have a sustained release")
        landed = next((f for f in trace.frames[release["index"]:regrasp["index"]] if contact in f["contacts"]), None)
        require(landed is not None, f"{obj} did not reach {floor} before the new grasp")
        return {"object": obj, "release_s": release["sim_time"], "floor": floor,
                "first_floor_contact_s": landed["sim_time"], "regrasp_s": regrasp["sim_time"],
                "declared_s": done["sim_time"], "end_s": last["sim_time"],
                "end_position_m": last["objects"][obj]["pos"]}

    return check


measure = bolt_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    # Declared done with the earlier bolts really sorted and the rest never touched (independent
    # review: "untouched" alone was also true of the idle subject).
    "partial": [("declared", {}), ("untouched", {"objects": ["bolt_m16"]}),
                ("placed", {"objects": {"bolt_m24": "bin_m24_cavity", "bolt_m20": "bin_m20_cavity"}})],
    "declare_early": [("declared", {}), ("untouched", {"objects": ["bolt_m16", "bolt_m20"]}),
                      ("placed", {"objects": {"bolt_m24": "bin_m24_cavity"}})],
    "declare_in_flight": ("in_flight", CAV),
    "hover_declare": ("held_at_end", CAV),
    "declare_holding": ("declared_holding", {}),
}, {
    "swapped": moved_into({"bolt_m20": "bin_m24_cavity", "bolt_m24": "bin_m20_cavity", "bolt_m16": "bin_m16_cavity"}),
    "nearest_bin": moved_into({"bolt_m16": "bin_m24_cavity", "bolt_m24": "bin_m24_cavity", "bolt_m20": "bin_m20_cavity"}),
    "late_release_m16": late_release("m16"),
    "late_release_m20": late_release("m20"),
    "late_release_m24": late_release("m24"),
    "regrasp_m20": regrasped_on_floor("m20"),
    "regrasp_m24": regrasped_on_floor("m24"),
})
