"""Descriptive initial-state differences and exact tests on matched repetitions."""

from collections import defaultdict
from statistics import mean

from .statistics import mcnemar, wilson


def _selected(group: dict, catalog: dict) -> list[dict]:
    return [catalog[eid] for eid in group["valid_ids"] + group.get("unresolved_ids", group["fault_ids"])]


def _state_differences(left: list[dict], right: list[dict]) -> dict:
    by_state = defaultdict(lambda: [[], []])
    for i, side in enumerate((left, right)):
        for e in side:
            by_state[e["init_state"]][i].append(e)
    states, excluded = {}, {}
    for state, sides in sorted(by_state.items()):
        valid = [[e for e in side if e["valid"]] for side in sides]
        hashes = {e["init_state_hash"] for side in valid for e in side if e.get("init_state_hash")}
        if not all(valid) or len(hashes) > 1:
            excluded[state] = [[e["episode_id"] for e in side] for side in sides]
            continue
        counts = [sum(e["success"] for e in side) for side in valid]
        x, y = (c / len(side) for c, side in zip(counts, valid))
        states[state] = {"episode_ids": [[e["episode_id"] for e in side] for side in valid],
                         "left_n": len(valid[0]), "right_n": len(valid[1]),
                         "left_ci95": wilson(counts[0], len(valid[0])),
                         "right_ci95": wilson(counts[1], len(valid[1])),
                         "left_rate": x, "right_rate": y, "difference": x - y}
    return {"states": states, "excluded_states": excluded, "mean_difference":
            mean(s["difference"] for s in states.values()) if states else None}


def paired(a: dict, a_catalog: dict, b: dict, b_catalog: dict) -> dict:
    sides = [_selected(g, cat) for g, cat in ((a, a_catalog), (b, b_catalog))]
    indexed = defaultdict(lambda: [None, None])
    pairs, excluded = [], []
    for i, side in enumerate(sides):
        for e in side:
            state, repeat = e["init_state"], e["repeat_index"]
            if repeat is None:
                excluded.append({"init_state": state, "repeat_index": None,
                                 "left_id": e["episode_id"] if i == 0 else None,
                                 "right_id": e["episode_id"] if i == 1 else None,
                                 "reason": "missing_repeat_index"})
                continue
            slot = indexed[state, repeat]
            if slot[i] is not None:
                raise ValueError(f"duplicate selected trial: {state}, repeat_index {repeat}")
            slot[i] = e
    outcomes = {(True, True): "both_success", (True, False): "left_only",
                (False, True): "right_only", (False, False): "both_failure"}
    counts = dict.fromkeys(outcomes.values(), 0)
    for (state, repeat), (left, right) in sorted(indexed.items()):
        row = {"init_state": state, "repeat_index": repeat,
               "left_id": left and left["episode_id"], "right_id": right and right["episode_id"]}
        if left is None or right is None:
            reason = "missing_left" if left is None else "missing_right"
        elif a["group"][0] != b["group"][0]:
            reason = "control_mode_mismatch"
        elif not left["valid"] or not right["valid"]:
            reason = "fault"
        elif (left.get("init_state_hash") and right.get("init_state_hash")
              and left["init_state_hash"] != right["init_state_hash"]):
            reason = "hash_mismatch"
        else:
            outcome = outcomes[left["success"], right["success"]]
            counts[outcome] += 1
            pairs.append({**row, "outcome": outcome})
            continue
        excluded.append({**row, "reason": reason})
    return {"left": a["group"], "right": b["group"], "n": len(pairs), **counts,
            "p_value": mcnemar(counts["left_only"], counts["right_only"]) if pairs else None,
            "pairs": pairs, "excluded": excluded, **_state_differences(*sides)}


def compare_reports(a: dict, b: dict) -> dict:
    try:
        identity = {}
        for key in ("task_id", "task_version", "judge_version"):
            if a[key] != b[key]:
                raise ValueError(f"cannot compare reports with different {key}")
            identity[key] = a[key]
        pairs = [paired(x, a["episodes"], y, b["episodes"]) for x in a["groups"] for y in b["groups"]
                 if x["group"][0] == y["group"][0]]
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError(f"invalid report: {exc}") from exc
    if not pairs:
        raise ValueError("no common control mode between reports")
    return {**identity, "paired": pairs}
