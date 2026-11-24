import json
from dataclasses import replace
from pathlib import Path
from urllib.parse import unquote

import pytest

from rrl.metrics import Episode, aggregate, compare_reports, episode
from rrl.metrics.statistics import wilson
from rrl.metrics.usage import spend
from rrl.trace import Trace


def run(eid, state, action, sim, inference, usd, fault=False):
    return Episode(eid, f"{eid}.jsonl", "demo", "policy", "continuous", state, None,
                   not fault, action is not None, "fault" if fault else "subject_done",
                   "sim" if fault else None, action, sim, inference, usd, usd)


def mixed_batch():
    return [run("a1", "a", 1, 6, 0.25, 1), run("a2", "a", 3, 7, 0.5, 2),
            run("b1", "b", 2, 8, 1.25, 3), run("b2", "b", None, 20, 2, 6),
            run("fault", "b", None, 100, 40, 99, True)]


def test_hand_calculated_mixed_batch():
    result = aggregate(mixed_batch(), k=2)
    g = result["groups"][0]
    assert g["valid_ids"] == ["a1", "a2", "b1", "b2"]
    assert g["success_ids"] == ["a1", "a2", "b1"]
    assert g["fault_ids"] == ["fault"] and g["success_rate"] == 3 / 4
    assert g["pass_k"]["rate"] == 1 / 2
    assert g["pass_k"]["states"] == {
        "a": {"n": 2, "c": 2, "episode_ids": ["a1", "a2"], "estimate": 1},
        "b": {"n": 2, "c": 1, "episode_ids": ["b1", "b2"], "estimate": 0}}
    assert g["median_action_s"] == 2
    assert g["action_times_s"] == {"a1": 1, "a2": 3, "b1": 2}
    assert g["known_cost_usd"] == 12 and g["cost_per_success_usd"] == 4
    assert g["sim_s_per_success"] == 41 / 3
    assert g["inference_s_per_success"] == 4 / 3
    for eid, sample in result["episodes"].items():
        assert sample["trace_path"] == f"{eid}.jsonl"


def test_combinations_use_every_trial_independent_of_repeat_order():
    base = mixed_batch()[0]
    rows = [replace(base, episode_id=f"r{4-i}", repeat_index=i, success=i != 2)
            for i in range(5)]
    rep = aggregate(rows)["groups"][0]["pass_k"]
    assert rep["k"] == 3 and rep["rate"] == 4 / 10
    assert rep["states"]["a"]["episode_ids"] == ["r0", "r1", "r2", "r3", "r4"]
    assert not rep["excluded"]
    rows[-1] = replace(rows[-1], repeat_index=None)
    rep = aggregate(rows)["groups"][0]["pass_k"]
    assert rep["rate"] == 4 / 10
    rows[-1] = replace(rows[-1], repeat_index=0)
    with pytest.raises(ValueError, match="duplicate attempt"):
        aggregate(rows)


def test_unpriced_zero_success_and_all_faults():
    rows = mixed_batch()
    rows[3] = replace(rows[3], known_cost_usd=2, cost_usd=None)
    g = aggregate(rows)["groups"][0]
    assert g["unpriced_ids"] == ["b2"] and g["known_cost_usd"] == 8
    assert g["cost_per_success_usd"] is None
    g = aggregate(rows[3:])["groups"][0]
    assert g["median_action_s"] is None and g["sim_s_per_success"] is None
    assert g["success_rate"] == 0 and g["pass_k"]["rate"] is None
    g = aggregate(rows[-1:])["groups"][0]
    assert g["valid_ids"] == [] and g["success_rate"] is None
    assert g["fault_ids"] == ["fault"]


def test_independent_clocks_and_unknown_cost():
    header = {"episode_id": "fees", "subject": {"type": "policy", "name": "x"},
              "control_mode": "joint_position", "init_state": "s"}
    decisions = [{"wall_start": 11, "wall_end": 15, "usage": {"usd": 0.1}},
                 {"wall_start": 17, "wall_end": 18, "usage": {"usd": 0.2}}]
    trace = Trace(header, [{"sim_time": 4}, {"sim_time": 8}, {"sim_time": 10}], decisions, {})
    verdict = {"success": True, "success_time": 10, "valid": True, "hold": {"start_frame": 1},
               "reason": "success", "fault_kind": None, "success_once": True, "success_at_end": True,
               "stage_reached": None, "budget_limits": []}
    e = episode(trace, verdict, Path("fees.jsonl"))
    assert (e.action_s, e.sim_elapsed_s, e.inference_s) == (4, 6, 5)
    assert e.cost_usd == e.known_cost_usd == 0.3
    decisions[0]["usage"] = None
    assert spend(decisions) == (0.2, None)
    assert spend([]) == (0, 0)


def test_paired_comparison_weights_common_initial_states_equally():
    left = mixed_batch()
    left.append(replace(left[0], episode_id="a3"))
    right = [replace(e, control_mode="ee_position")
             for e in [run("ra", "a", None, 4, 0, 0), run("rb", "b", 1, 6, 0, 0),
                       run("rc", "c", 2, 8, 0, 0)]]
    summary = aggregate(left + right)
    assert len(summary["groups"]) == 2
    p = summary["paired"][0]
    assert p["states"]["a"]["difference"] == 1
    assert p["states"]["b"]["difference"] == -0.5
    assert p["states"]["b"]["episode_ids"] == [["b1", "b2"], ["rb"]]
    assert p["excluded_states"] == {"c": [[], ["rc"]]} and p["mean_difference"] == 0.25
    assert p["states"]["b"]["left_n"] == 2 and p["states"]["b"]["right_ci95"] == wilson(1, 1)
    assert p["n"] == 0 and p["p_value"] is None
    assert all(row["reason"] == "missing_repeat_index" for row in p["excluded"])
    for e in right:
        assert e.control_mode == p["right"][0]


def test_group_identity_includes_subject_type_and_name():
    a = mixed_batch()[0]
    b = replace(a, episode_id="b", subject_type="api")
    c = replace(a, episode_id="c", subject="other")
    assert len(aggregate([a, b, c])["groups"]) == 3
    with pytest.raises(ValueError, match="duplicate episode_id"):
        aggregate([a, a])
    with pytest.raises(ValueError, match="positive integer"):
        aggregate([a], k=0)


def test_report_round_trip_with_path_provenance(tmp_path):
    from rrl.task import load_task
    from rrl.report import write_report
    from rrl.trace import write_trace
    from tests.fixtures.pharmacy import TASK_DIR, records

    directory, out = tmp_path / "trace files", tmp_path / "reports"
    directory.mkdir()
    task = load_task(TASK_DIR)
    trials = [("reference", "shelf_a", "a1", 0.02), ("reference", "shelf_a", "a2", 0.03),
              ("reference", "shelf_b", "b1", 0.04), ("idle", "shelf_b", "still", 0.06),
              ("idle", "shelf_b", "crash", 0.50)]
    for repeat, (case, initial, label, unit_price) in enumerate(trials):
        rows = records(case=case, init_state=initial, episode_id=label, repeat_index=repeat)
        for decision in (row for row in rows if row["type"] == "decision" and not row.get("subject_done")):
            decision["usage"]["usd"] = unit_price
        if label == "crash":
            rows[-1].update(reason="fault", fault_kind="infra")
        write_trace(directory / f"{label}.jsonl", rows)
    write_report(directory, task, out, k=2)
    data = json.loads((out / "report.json").read_text(encoding="utf-8"))
    md = (out / "report.md").read_text(encoding="utf-8")
    g = data["groups"][0]
    assert g["success_rate"] == 3 / 4 and g["fault_ids"] == ["crash"]
    assert g["pass_k"]["rate"] == 1 / 2 and g["cost_per_success_usd"] == 0.2
    assert g["median_action_s"] == 0.7 and g["sim_s_per_success"] == 5.2 / 3
    assert g["inference_s_per_success"] == pytest.approx(0.32 / 3)
    for eid, e in data["episodes"].items():
        assert (out / e["trace_path"]).resolve() == directory / f"{eid}.jsonl"
        assert f"| {eid} |" in md and f"]({e['trace_path']})" in unquote(md)
    assert "已知费用小计" in md and "pass^2" in md

def test_hand_computed_pass_1_and_pass_3_weight_initial_states_equally():
    base = mixed_batch()[0]
    rows = [replace(base, episode_id=f"{state}-{i}", init_state=state, repeat_index=i, success=i < c)
            for state, n, c in [("a", 3, 3), ("b", 3, 2), ("c", 3, 0), ("short", 1, 1)]
            for i in range(n)]
    g = aggregate(rows, init_states=["a", "b", "c", "short", "unused"])["groups"][0]
    assert g["n"] == 10 and g["success_rate"] == 6 / 10
    assert g["pass_1"]["rate"] == pytest.approx(2 / 3)
    assert g["pass_k"]["rate"] == pytest.approx(1 / 3)
    assert g["pass_k"]["excluded"]["short"] == {"n": 1, "c": 1, "episode_ids": ["short-0"], "estimate": None}
    assert g["pass_k"]["excluded"]["unused"]["n"] == 0
    assert g["pass_1"]["states"]["a"]["ci95"] == wilson(3, 3)


@pytest.mark.parametrize(("c", "n", "bounds"), [
    (3, 4, [0.3006418426, 0.9544127392]), (0, 10, [0, 0.2775327999]),
    (10, 10, [0.7224672001, 1]),
])
def test_wilson_reference_values(c, n, bounds):
    assert wilson(c, n) == pytest.approx(bounds, abs=1e-9)
    assert wilson(0, 0) is None


def report_data(rows):
    return {"task_id": "x", "task_version": "1", "judge_version": "2", **aggregate(rows)}


def test_exact_mcnemar_and_audit_of_unmatched_trials():
    base = mixed_batch()[0]
    # The six discordant pairs split 5:1. P(two-sided) = 2 * (1 + 6) / 64.
    left_wins = [True] * 5 + [False, True, False]
    right_wins = [False] * 5 + [True, True, False]
    left = [replace(base, episode_id=str(i), repeat_index=i, success=x) for i, x in enumerate(left_wins)]
    right = [replace(e, subject="other", success=x) for e, x in zip(left, right_wins)]
    left.extend([replace(base, episode_id="gone", repeat_index=8),
                 replace(base, episode_id="no-repeat", repeat_index=None),
                 replace(base, episode_id="hash-a", repeat_index=9, init_state_hash="hash-A"),
                 replace(base, episode_id="crash", repeat_index=10, valid=False, success=False)])
    right.extend([replace(right[0], episode_id="hash-b", repeat_index=9, init_state_hash="hash-B"),
                  replace(right[0], episode_id="finished", repeat_index=10)])
    a, b = report_data(left), report_data(right)
    p = compare_reports(a, b)["paired"][0]
    assert p["n"] == 8
    assert (p["left_only"], p["right_only"], p["both_success"], p["both_failure"]) == (5, 1, 1, 1)
    assert p["p_value"] == 14 / 64
    assert base.init_state in p["excluded_states"]  # One state ID has two different layouts.
    assert sorted(row["reason"] for row in p["excluded"]) == ["fault", "hash_mismatch", "missing_repeat_index", "missing_right"]
    assert compare_reports(b, a)["paired"][0]["p_value"] == p["p_value"]
    assert compare_reports(a, a)["paired"][0]["p_value"] == 1
    for key in ("task_id", "task_version", "judge_version"):
        with pytest.raises(ValueError, match=key):
            compare_reports(a, {**b, key: "different"})
    other_lane = report_data([replace(right[0], control_mode="joint_position")])
    with pytest.raises(ValueError, match="control mode"):
        compare_reports(a, other_lane)


def test_attempt_selection_uses_number_and_keeps_unresolved_trials_visible():
    base = replace(mixed_batch()[0], repeat_index=0)
    fault = replace(base, valid=False, success=False, reason="fault", fault_kind="sim")
    rows = [replace(base, episode_id="z", attempt=1), replace(base, episode_id="y", success=False, attempt=2),
            replace(fault, episode_id="x", attempt=3), replace(fault, episode_id="w", repeat_index=1),
            replace(fault, episode_id="v", repeat_index=1, attempt=2)]
    g = aggregate(rows)["groups"][0]
    assert g["valid_ids"] == ["y"] and g["success_rate"] == 0
    assert g["rerun_count"] == 3 and g["trial_count"] == 2 and g["n"] == 1
    assert g["fault_ids"] == ["v", "w", "x"] and g["unresolved_ids"] == ["v"]
    by_repeat = {trial["repeat_index"]: trial for trial in g["retries"]}
    assert by_repeat[0]["attempt_ids"] == ["z", "y", "x"] and by_repeat[0]["selected_id"] == "y"
    assert by_repeat[1]["attempt_ids"] == ["w", "v"] and by_repeat[1]["selected_id"] is None


def test_missing_attempt_archive_is_visible():
    last = replace(mixed_batch()[0], repeat_index=0, attempt=3)
    group = aggregate([last])["groups"][0]
    assert group["n"] == 1 and group["rerun_count"] == 2
    retry, = group["retries"]
    assert retry["selected_id"] == last.episode_id and retry["missing_attempt_count"] == 2


def test_report_selects_recovered_attempt_and_shows_second_stage(tmp_path):
    from rrl.report import write_report
    from rrl.task import load_task
    from rrl.trace import write_trace
    from tests.fixtures.pharmacy import TASK_DIR, records

    traces = tmp_path / "traces"
    traces.mkdir()
    retry = records(episode_id="second", attempt=2)
    failed_header = {**retry[0], "episode_id": "first", "attempt": 1}
    write_trace(traces / "z.jsonl", [failed_header, {"type": "end", "reason": "fault", "fault_kind": "sim"}])
    write_trace(traces / "a.jsonl", retry)
    write_trace(traces / "b.jsonl", records("still_held", episode_id="lifted", repeat_index=1))
    out = tmp_path / "report"
    write_report(traces, load_task(TASK_DIR), out)
    data = json.loads((out / "report.json").read_text(encoding="utf-8"))
    g = data["groups"][0]
    assert g["n"] == g["trial_count"] == 2
    assert g["success_rate"] == 1 / 2 and g["ci95"] == wilson(1, 2)
    assert g["rerun_count"] == 1 and g["fault_ids"] == ["first"] and g["unresolved_ids"] == []
    assert g["retries"] == [{"init_state": "shelf_a", "repeat_index": 0,
                             "attempt_ids": ["first", "second"], "selected_id": "second"}]
    assert g["stage_counts"] == {"2": 1, "4": 1}
    assert data["episodes"]["lifted"]["stage_reached"] == 2 and not data["episodes"]["lifted"]["success"]


def test_report_counts_first_stopping_limit_from_real_records(tmp_path):
    from rrl.report import write_report
    from rrl.task import load_task
    from rrl.trace import write_trace
    from tests.fixtures.pharmacy import TASK_DIR, records

    traces = tmp_path / "traces"
    traces.mkdir()
    task = load_task(TASK_DIR).overridden({"budget.max_sim_s": 0.75, "budget.max_decisions": 4,
                                          "budget.max_cost_usd": 0.5})
    for i, name in enumerate(("time", "decisions", "cost")):
        rows = records(episode_id=name, repeat_index=i)
        decisions = [row for row in rows if row["type"] == "decision"]
        if name == "cost":
            decisions[0]["usage"]["usd"] = 0.51
        elif name == "decisions":
            last = decisions[-1]
            rows.insert(rows.index(last) + 1, {**last, "index": last["index"] + 1,
                                               "wall_start": last["wall_end"]})
        write_trace(traces / f"{name}.jsonl", rows)
    g = write_report(traces, task, tmp_path / "out")["groups"][0]
    assert g["n"] == 3 and g["success_rate"] == 0
    assert g["budget_limit_counts"] == {
        "max_sim_s": 1, "max_decisions": 1, "max_cost_usd": 1, "unknown": 0}
