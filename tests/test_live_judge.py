import pytest

from rrl.judge import judge
from rrl.judge.live import LiveJudge
from rrl.task import load_task
from rrl.trace import Trace
from tests.fixtures.pharmacy import TASK_DIR, records, task_data


@pytest.mark.parametrize("case", ["reference", *(row["path"].split("#")[1]
                                                for row in task_data()["wrong_solutions"])])
def test_live_judge_matches_each_offline_prefix(case):
    data = records(case)
    task = load_task(TASK_DIR)
    trace = Trace(data[0], [], [])
    live = LiveJudge(task, trace)
    for row in data[1:-1]:
        (trace.frames if row["type"] == "frame" else trace.decisions).append(row)
        stop = live.observe(row)
        offline = judge(task, trace)
        assert live.result() == offline
        assert stop == (None if offline["reason"] == "running" else offline)
    trace.end = data[-1]
    assert live.result() == judge(task, trace)


def test_changed_layout_hash_excludes_stale_evidence():
    task = load_task(TASK_DIR)
    header, frame = records()[:2]
    header["init_state_hash"] = "wrong"
    trace = Trace(header, [frame], [])
    live = LiveJudge(task, trace)
    assert live.observe(frame) == judge(task, trace)
    assert live.result()["stop_frame"] == -1
