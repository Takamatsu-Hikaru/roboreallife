from copy import deepcopy

import pytest

from rrl.judge import judge
from rrl.task import load_task
from rrl.trace import Trace, read_trace, write_trace
from tests.fixtures.pharmacy import TASK_DIR, records, task_data


@pytest.fixture(scope="module")
def task():
    return load_task(TASK_DIR)


@pytest.fixture
def trace(tmp_path):
    def save(data):
        path = tmp_path / "episode.jsonl"
        write_trace(path, data)
        return read_trace(path)
    return save


def false_at_end(result):
    return {name for name in task_data()["success"]["all"] if not result["conditions"][name]["at_end"]}


def test_reference_and_frame_evidence(task, trace):
    for init in task.init_states:
        episode = trace(records(init_state=init))
        assert all(d["input"]["instruction"] == task_data()["instruction"] and d["input"]["images"]
                   for d in episode.decisions)
        result = judge(task, episode)
        assert result["valid"] and result["success"]
        assert result["judge_version"]
        assert result["success_time"] == 1.3
        assert episode.frames[result["hold"]["start_frame"]]["sim_time"] == 0.7
        assert episode.frames[result["hold"]["confirmed_frame"]]["sim_time"] == 1.3
        # Judge 2.1: a release is confirmed once the jaws have been free for GRIP_GAP_S (0.1 s), so
        # the carried condition turns true 0.1 s after the physical release at 0.5 s.
        first = {"inside_region": 0.6, "supported_by": 0.6, "was_carried_into": 0.6,
                 "not_held": 0, "at_rest": 0, "others_undisturbed": 0,
                 "grasped_target": 0.1, "lifted_target": 0.2}
        assert set(result["conditions"]) == set(first)
        for name, when in first.items():
            condition = result["conditions"][name]
            assert condition["ever"] and condition["first_time"] == when
            assert episode.frames[condition["evidence_frame"]]["sim_time"] == when


@pytest.mark.parametrize("wrong", task_data()["wrong_solutions"], ids=lambda w: w["path"].split("#")[1])
def test_declared_wrong_solutions(task, trace, wrong):
    name = wrong["path"].split("#")[1]
    result = judge(task, trace(records(name)))
    assert result["valid"] and not result["success"]
    assert result["success_time"] is None
    assert false_at_end(result) == set(wrong["expected_failures"])
    if name == "slide_out":
        assert all(c["ever"] for c in result["conditions"].values())
        assert result["hold"]["longest_s"] == pytest.approx(0.2)


def test_roll_in_matches_successful_endpoint(task, trace):
    good, rolling = trace(records()), trace(records("roll_in"))
    assert rolling.frames[-1] == good.frames[-1]
    condition = judge(task, rolling)["conditions"]["was_carried_into"]
    assert not condition["ever"] and condition["evidence_frame"] is None


@pytest.mark.parametrize("changes", [{"release_x": 0.3}, {"lift": False}])
def test_grasp_alone_does_not_establish_a_carry(task, trace, changes):
    episode = trace(records(**changes))
    assert any("box_a" in f["holding"] for f in episode.frames)
    result = judge(task, episode)
    assert not result["success"]
    assert false_at_end(result) == {"was_carried_into"}


@pytest.mark.parametrize(("dwell", "success"), [(0.499999, False), (0.5, True)])
def test_dwell_boundary(task, trace, dwell, success):
    result = judge(task, trace(records(dwell=dwell)))
    assert result["success"] is success
    assert not false_at_end(result)
    assert result["hold"]["longest_s"] == pytest.approx(dwell, abs=1e-12)
    assert result["success_time"] == (1.2 if success else None)


def test_disjoint_intervals_do_not_add_up(task, trace):
    data = records()
    data[-2].update(sim_time=1.6, wall_time=1.68)
    interrupted = next(r for r in data if r["type"] == "frame" and r["sim_time"] == 0.9)
    restart = deepcopy(interrupted)
    interrupted["objects"]["box_a"]["lin_vel"] = [0.02, 0, 0]
    restart["sim_time"], restart["wall_time"] = 1.2, 1.28
    restart["index"] = data[-2]["index"]
    data[-2]["index"] += 1
    data.insert(-2, restart)
    result = judge(task, trace(data))
    assert not result["success"] and not false_at_end(result)
    assert result["hold"]["longest_s"] == pytest.approx(0.4)


def test_transient_disturbance_is_remembered(task, trace):
    data = records("knock_neighbor")
    first = next(r for r in data if r["type"] == "frame")
    for frame in (r for r in data if r["type"] == "frame" and r["sim_time"] >= 0.7):
        frame["objects"]["box_c"] = deepcopy(first["objects"]["box_c"])
        frame["contacts"].append(["box_c", "shelf"])
    result = judge(task, trace(data))
    assert not result["success"]
    assert false_at_end(result) == {"others_undisturbed"}


def test_contact_and_height_both_required_for_support(task, trace):
    for below, remove_contact in [(True, False), (False, True)]:
        data = records()
        for frame in (r for r in data if r["type"] == "frame" and r["sim_time"] >= 0.6):
            if below:
                frame["objects"]["box_a"]["pos"][2] = -0.05
            if remove_contact:
                frame["contacts"].remove(["box_a", "basket_floor"])
        result = judge(task, trace(data))
        assert not result["success"] and not result["conditions"]["supported_by"]["ever"]


@pytest.mark.parametrize("changes", [{"x": -0.08, "y": 0.05}, {"yaw": 90}])
def test_unrestricted_placement(task, trace, changes):
    result = judge(task, trace(records(**changes)))
    assert result["success"] and result["success_time"] == 1.3


def test_box_rotates_with_quaternion_at_boundary(task, trace):
    assert judge(task, trace(records(x=0.125, yaw=90)))["success"]
    result = judge(task, trace(records(x=0.125, yaw=0)))
    assert not result["success"] and false_at_end(result) == {"inside_region"}


def test_margin_counts_full_thickness_near_side_wall(task, trace):
    episode = trace(records(x=0.1095))
    assert judge(task, episode)["success"]
    result = judge(task, episode, {"conditions.inside_region.params.margin": 0.0009})
    assert not result["success"] and false_at_end(result) == {"inside_region"}


def test_stillness_uses_speed_norm(task, trace):
    data = records()
    for frame in (r for r in data if r["type"] == "frame" and r["sim_time"] >= 0.7):
        frame["objects"]["box_a"]["lin_vel"] = [0.008, 0.008, 0]
    result = judge(task, trace(data))
    assert not result["success"] and false_at_end(result) == {"at_rest"}


def test_rejudge_is_local_and_repeatable(task, trace):
    episode = trace(records("wrong_box"))
    before = judge(task, episode)
    assert not before["success"] and "was_carried_into" in false_at_end(before)
    assert judge(task, episode, {"target": "box_b"})["success"]
    assert judge(task, episode) == before
    short = trace(records(dwell=0.499999))
    assert not judge(task, short)["success"]
    assert judge(task, short, {"success.hold_s": 0.4})["success"]


@pytest.mark.parametrize("budget", ["max_sim_s", "max_decisions", "max_cost_usd"])
def test_recompute_each_budget_from_evidence(task, trace, budget):
    data = records()
    if budget == "max_sim_s":
        data[-2].update(sim_time=10.1, wall_time=10.18)
    elif budget == "max_decisions":
        decision = next(r for r in data if r["type"] == "decision" and r["index"] == 3)
        insertion = data.index(decision) + 1
        for index in range(4, 21):
            extra = deepcopy(decision)
            extra.update(index=index, wall_start=decision["wall_end"], wall_end=decision["wall_end"])
            data.insert(insertion, extra)
            insertion += 1
    else:
        next(r for r in data if r["type"] == "decision")["usage"]["usd"] = 1
    result = judge(task, trace(data))
    assert result["valid"] and not result["success"] and budget in result["budget_exceeded"]
    assert result["fault_kind"] is None


def test_success_before_declared_exhaustion(task, trace):
    data = records()
    data[-1]["reason"] = "budget_exhausted"
    result = judge(task, trace(data))
    assert result["valid"] and result["success"] and result["reason"] == "success"
    assert result["budget_limits"] == []


@pytest.mark.parametrize("kind", ["sim", "judge", "infra", "subject_crash"])
def test_fault_after_success_is_still_a_fault(task, trace, kind):
    data = records()
    data[-1].update(reason="fault", fault_kind=kind)
    result = judge(task, trace(data))
    assert not result["valid"] and not result["success"]
    assert result["fault_kind"] == kind


def test_release_position_is_measured_at_transition(task, trace):
    data = records()
    last_held = next(f for f in data if f.get("sim_time") == 0.4 and f["type"] == "frame")
    last_held["objects"]["box_a"]["pos"][0] = 0.4
    result = judge(task, trace(data))
    assert result["success"]
    release = next(f for f in data if f.get("sim_time") == 0.5)
    release["objects"]["box_a"]["pos"][0] = 0.4
    result = judge(task, trace(data))
    assert not result["success"] and false_at_end(result) == {"was_carried_into"}


def test_closed_rotated_boundary_and_spurious_remote_contact(task, trace):
    assert judge(task, trace(records(x=0.132, yaw=90)))["success"]
    result = judge(task, trace(records(x=0.5)))
    assert not result["conditions"]["supported_by"]["ever"]


def test_budget_exact_limit_and_partial_usage(task, trace):
    data = records()
    decisions = [r for r in data if r["type"] == "decision"]
    for d in decisions:
        d["usage"]["usd"] = 0.025
    episode = trace(data)
    result = judge(task, episode, {"budget.max_cost_usd": 0.1, "budget.max_sim_s": 1.3,
                                   "budget.max_decisions": len(decisions)})
    assert result["success"] and not result["budget_exceeded"]
    decisions[0]["usage"] = None
    result = judge(task, trace(data), {"budget.max_cost_usd": 0.07})
    assert result["valid"] and not result["success"] and not result["cost_complete"]
    assert result["budget_exceeded"] == ["max_cost_usd"]


def test_fault_with_no_frames_and_mismatched_actual_input(task, trace):
    data = records()
    result = judge(task, trace([data[0], {"type": "end", "reason": "fault", "fault_kind": "sim"}]))
    assert not result["valid"] and result["hold"]["confirmed_frame"] is None
    first_decision = next(r for r in data if r["type"] == "decision")
    first_decision["input"]["instruction"] = "错发给考生的另一道题面"
    result = judge(task, trace(data))
    assert not result["valid"] and result["fault_kind"] == "infra"
    assert result["input_mismatch_decisions"] == [0]


@pytest.mark.parametrize(("key", "value"), [("task_version", "other"), ("task_id", "other"),
                                          ("init_state", "other")])
def test_incompatible_trace_is_rejected(task, trace, key, value):
    data = records()
    data[0][key] = value
    with pytest.raises(ValueError):
        judge(task, trace(data))


def test_confirmed_then_removed_and_overspent(task, trace):
    data = records()
    confirmed = data[-2]
    confirmed.update(sim_time=1.2, wall_time=1.28)
    late_decision = deepcopy(next(r for r in data if r["type"] == "decision"))
    late_decision.update(index=4, sim_time=1.2, wall_start=1.3, wall_end=1.4)
    late_decision["usage"]["usd"] = 100
    removed = deepcopy(confirmed)
    removed.update(index=confirmed["index"] + 1, sim_time=20, wall_time=21)
    removed["objects"]["box_a"]["pos"][0] = 5
    data[-1:-1] = [late_decision, removed]
    result = judge(task, trace(data))
    assert result["success"] and result["success_time"] == 1.2 and result["success_once"]
    assert not result["success_at_end"] and not result["budget_exceeded"]
    assert result["hold"]["confirmed_frame"] == confirmed["index"]


def test_prefix_verdict_at_every_frame(task, trace):
    full = trace(records())
    expected = judge(task, full)
    for i, frame in enumerate(full.frames):
        decisions = [d for d in full.decisions if d["sim_time"] < frame["sim_time"]]
        result = judge(task, Trace(full.header, full.frames[:i+1], decisions))
        if i < expected["hold"]["confirmed_frame"]:
            assert not result["success"] and result["reason"] == "running"
        else:
            assert result == expected


def test_subject_done_wait_excludes_late_confirmation(task, trace):
    data = records()
    decision = next(r for r in data if r["type"] == "decision" and r["index"] == 3)
    decision["subject_done"] = True  # t=.4 before the conditions become true at .7
    data[-1]["reason"] = "subject_done"
    full = trace(data)
    # A prefix in the wait interval keeps running, at its deadline the runner stops.
    for cutoff, reason in [(0.8, "running"), (0.9, "subject_done"), (1.3, "subject_done")]:
        frames = [f for f in full.frames if f["sim_time"] <= cutoff]
        result = judge(task, Trace(full.header, frames, full.decisions))
        assert result["reason"] == reason and result["valid"] and not result["success"]
    # Dropping the deadline frame cannot convert a later confirmation to a pass.
    full.frames = [f for f in full.frames if f["sim_time"] != 0.9]
    assert not judge(task, full)["success"]


def test_ending_before_declared_wait_is_infrastructure_fault(task, trace):
    data = records()
    decision = next(r for r in data if r["type"] == "decision" and r["index"] == 3)
    decision["subject_done"] = True
    data = [r for r in data[:-1] if r.get("sim_time", 0) <= 0.7] + [dict(type="end", reason="subject_done")]
    result = judge(task, trace(data))
    assert not result["valid"] and result["fault_kind"] == "infra"


def test_lift_threshold_exact_below_and_override(task, trace):
    for z, expected in [(0.221, False), (0.23, True)]:
        data = records()
        for row in data:
            if row["type"] == "frame" and row["sim_time"] in (0.2, 0.4, 0.5):
                row["objects"]["box_a"]["pos"][2] = z  # pre-grasp z = 0.22 m
        recorded = trace(data)
        result = judge(task, recorded)
        assert result["conditions"]["was_carried_into"]["ever"] is expected
        assert result["success"] is expected
        assert judge(task, recorded, {"conditions.was_carried_into.params.min_lift": 0.001})["success"]


def test_init_hash_mismatch_fault_even_without_end_or_frames(task, trace):
    data = records()
    data[0]["init_state_hash"] = "other-layout"
    for recording in [trace(data), Trace(data[0], [], [])]:
        result = judge(task, recording)
        assert result["reason"] == "fault" and result["fault_kind"] == "sim" and not result["valid"]
    del data[0]["init_state_hash"]
    assert judge(task, trace(data))["success"]


def test_stage_order_and_budget_boundary(task, trace):
    recording = trace(records())
    frames = [f for f in recording.frames if f["sim_time"] <= 0.4]
    assert judge(task, Trace(recording.header, frames, recording.decisions))["stage_reached"] == 2
    over = judge(task, recording, {"budget.max_sim_s": 0.4})
    assert over["stage_reached"] == 2 and over["budget_limits"] == ["max_sim_s"]


def test_budget_uses_first_breach_and_includes_same_decision_ties(task, trace):
    episode = trace(records())
    overrides = {"budget.max_decisions": 0, "budget.max_cost_usd": 0.02, "budget.max_sim_s": 0.1}
    assert judge(task, episode, overrides)["budget_limits"] == ["max_decisions"]
    overrides["budget.max_cost_usd"] = 0
    assert judge(task, episode, overrides)["budget_limits"] == ["max_decisions", "max_cost_usd"]


def test_explicit_budget_reason_disambiguates_equal_limits(task, trace):
    rows = records("idle")
    rows = [r for r in rows if not r.get("subject_done")]
    rows[-1] = {"type": "end", "reason": "budget_exhausted"}
    limits = {"budget.max_cost_usd": 0.04, "budget.max_decisions": 4}
    assert judge(task, trace(rows), limits)["budget_limits"] == ["unknown"]
    rows[-1]["limit"] = "max_decisions"
    assert judge(task, trace(rows), limits)["budget_limits"] == ["max_decisions"]
