import json
from copy import deepcopy

import pytest

from rrl.trace import read_trace, write_trace


@pytest.fixture
def records():
    header = {
        "type": "header", "schema_version": 1, "episode_id": "case-id",
        "task_id": "place", "task_version": "v0", "init_state": "s0", "repeat_index": 0,
        "control_mode": "ee_position", "subject": {"name": "fixture", "type": "policy"},
        "clock_rule": "paused_during_inference",
        "versions": dict.fromkeys(("judge", "simulator", "assets", "rrl"), "test-v0"),
    }
    state = {"pos": [0, 0, 1], "lin_vel": [0, 0, 0], "quat": [1, 0, 0, 0]}
    frame = {
        "type": "frame", "sim_time": 0.1, "wall_time": 2, "objects": {"box": state},
        "contacts": [["shelf", "box"]], "holding": [], "joint_pos": [1.234],
    }
    decision = {
        "type": "decision", "index": 0, "sim_time": 0.1, "wall_start": 2.1, "wall_end": 4.3,
        "input": {"instruction": "取药", "images": ["obs/0.png"], "proprioception": [0]},
        "action": {"grip": True}, "usage": {"input_tokens": 3, "output_tokens": 1,
                                             "usd": 0.002, "price_version": "v1"},
    }
    next_frame = deepcopy(frame)
    next_frame.update(sim_time=0.2, wall_time=4.4, holding=["box"], contacts=[])
    return [header, frame, decision, next_frame, {"type": "end", "reason": "subject_done"}]


def test_round_trip_preserves_evidence(records, tmp_path):
    path = tmp_path / "trace.jsonl"
    write_trace(path, iter(records))
    trace = read_trace(path)
    assert (trace.header, trace.frames, trace.decisions, trace.end) == (
        records[0], [records[1], records[3]], [records[2]], records[4],
    )
    assert [json.loads(line) for line in path.read_text("utf-8").splitlines()] == records


def test_indexed_frames_detect_dropped_sample(records, tmp_path):
    path = tmp_path / "indexed.jsonl"
    records.insert(-1, {**records[3], "sim_time": 0.3, "wall_time": 4.5})
    for index, frame in enumerate(row for row in records if row["type"] == "frame"):
        frame["index"] = index
    write_trace(path, records)
    assert [frame["index"] for frame in read_trace(path).frames] == [0, 1, 2]
    lines = path.read_text("utf-8").splitlines()
    del lines[3]
    path.write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(ValueError, match="expected frame index 1"):
        read_trace(path)
    for record_index in (1, 3):
        mixed = deepcopy(records)
        del mixed[record_index]["index"]
        with pytest.raises(ValueError, match="inconsistent use of frame.index"):
            write_trace(path, mixed)


@pytest.mark.parametrize(("location", "invalid"), [
    ((0, "schema_version"), True),
    ((0, "schema_version"), 2),
    ((0, "clock_rule"), "real_time"),
    ((0, "subject", "type"), "human"),
    ((0, "control_mode"), "pose"),
    ((0, "versions", "assets"), ""),
    ((0, "repeat_index"), -1),
    ((0, "attempt"), 0),
    ((0, "init_state_hash"), ""),
    ((1, "objects", "box", "quat"), [0, 0, 0, 0]),
    ((1, "objects", "box", "lin_vel"), [0, 0]),
    ((1, "objects", "box", "pos"), [True, 0, 0]),
    ((1, "contacts"), [["box"]]),
    ((1, "contacts"), [["box", "box"]]),
    ((1, "holding"), ["unknown"]),
    ((1, "sim_time"), -0.1),
    ((2, "sim_time"), 0.15),
    ((2, "wall_start"), 1.5),
    ((2, "wall_end"), 2),
    ((2, "index"), 1),
    ((2, "input", "images"), [42]),
    ((2, "usage", "input_tokens"), 1.5),
    ((2, "usage", "usd"), -0.1),
    ((2, "action"), None),
    ((2, "subject_done"), "true"),
    ((3, "wall_time"), 4),
    ((3, "sim_time"), 0.1),
    ((4, "reason"), "unknown"),
])
def test_invalid_record_has_path_and_line(records, location, invalid, tmp_path):
    row = records[location[0]]
    for key in location[1:-1]:
        row = row[key]
    row[location[-1]] = invalid
    path = tmp_path / "bad.jsonl"
    path.write_text("\n".join(map(json.dumps, records)), encoding="utf-8")
    with pytest.raises(ValueError, match=rf"bad\.jsonl:{location[0] + 1}:"):
        read_trace(path)


def test_fault_before_first_observation(records, tmp_path):
    path = tmp_path / "early-fault.jsonl"
    for kind in ("infra", "judge", "sim", "subject_crash"):
        end = {"type": "end", "reason": "fault", "fault_kind": kind}
        write_trace(path, [records[0], end])
        assert read_trace(path).frames == []
        assert read_trace(path).end == end
    for reason in ("success", "subject_done", "budget_exhausted", "fault"):
        with pytest.raises(ValueError):
            write_trace(path, [records[0], {"type": "end", "reason": reason}])


def test_done_stops_decisions_and_retry_identifies_slot(records, tmp_path):
    path = tmp_path / "retry.jsonl"
    records[0]["attempt"] = 2
    records[2]["subject_done"] = True
    records[-1]["reason"] = "success"
    write_trace(path, records)
    later = dict(records[2], index=1, sim_time=0.2, wall_start=4.5, wall_end=4.6)
    with pytest.raises(ValueError, match="decision after subject_done"):
        write_trace(path, [*records[:-1], later, records[-1]])
    del records[0]["repeat_index"]
    with pytest.raises(ValueError, match="retry requires repeat_index"):
        write_trace(path, records)


def test_named_budget_limit(records, tmp_path):
    path = tmp_path / "limit.jsonl"
    records[-1].update(reason="budget_exhausted", limit="max_sim_s")
    write_trace(path, records)
    for change in ({"limit": "bad"}, {"reason": "subject_done"}):
        with pytest.raises(ValueError, match="invalid end.limit"):
            write_trace(path, [*records[:-1], records[-1] | change])


def test_invalid_replacement_preserves_original(records, tmp_path):
    path = tmp_path / "run.jsonl"
    write_trace(path, records)
    original = path.read_bytes()
    for malformed in ([], records[:-1], records[1:], records + [records[1]],
                      [records[0], records[2], records[4]], [records[0], records[0], records[4]]):
        with pytest.raises(ValueError):
            write_trace(path, malformed)
        assert path.read_bytes() == original
    records[3]["objects"]["new-box"] = records[3]["objects"]["box"]
    with pytest.raises(ValueError, match="object set changed"):
        write_trace(path, records)
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("fragment", ['"n": NaN', '"n": 1e999', '"a": 1, "a": 2'])
def test_invalid_json_even_in_extra_fields(records, tmp_path, fragment):
    path = tmp_path / "invalid.jsonl"
    lines = list(map(json.dumps, records))
    lines[0] = lines[0][:-1] + ", " + fragment + "}"
    path.write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(ValueError, match=r"invalid\.jsonl:1:"):
        read_trace(path)
