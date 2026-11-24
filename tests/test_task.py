from pathlib import Path
from shutil import copytree

import pytest
import yaml

from rrl.task import load_task
from tests.fixtures.pharmacy import TASK_DIR, init_state_hash, records, task_data


def package(tmp_path: Path, data: dict) -> Path:
    directory = copytree(TASK_DIR, tmp_path / data["id"])
    (directory / "task.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return directory


@pytest.mark.parametrize(("path", "value", "error"), [
    (("draft",), False, "TODO"),
    (("draft",), "true", "boolean"),
    (("case_card", "evidence_level"), "prospect", "evidence_level"),
    (("case_card", "source", "url"), None, "source.url"),
    (("conditions", 0, "basis"), "务必面朝北", "quote"),
    (("conditions", 0, "basis"), " ", "basis"),
    (("conditions", 0, "kind"), "by_task_name", "unknown kind"),
    (("conditions", 0, "params", "region"), "ghost", "unknown region"),
    (("conditions", 0, "params", "margin"), -1, "threshold"),
    (("success", "all"), ["unlisted"], "unknown condition"),
    (("target",), "missing", "unknown object"),
    (("objects", 1, "name"), "box_a", "ambiguous"),
    (("scene", "regions", "basket_inner", "min"), [1, 2, 3], "inverted"),
    (("control_modes",), ["typo"], "control mode"),
    (("init_states",), ["s", "s"], "distinct"),
    (("init_states",), ["s", {"id": "s"}], "distinct"),
    (("init_states",), [{"id": "s", "hash": ""}], "hash"),
    (("init_states",), [{"hash": "a"}], "id"),
    (("stages",), ["missing"], "unknown condition"),
    (("stages",), ["inside_region", "inside_region"], "distinct"),
    (("budget", "max_decisions"), True, "integer"),
    (("budget", "max_cost_usd"), float("nan"), "finite"),
    (("success", "hold_s"), -0.5, "nonnegative"),
    (("wrong_solutions", 0, "expected_failures"), ["absent"], "expected_failures"),
    (("wrong_solutions", 0, "path"), "solutions.yaml#missing", "entry missing"),
    (("reference_solution",), "../elsewhere.py", "outside package"),
])
def test_invalid_task(tmp_path, path, value, error):
    data = task_data()
    node = data
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    with pytest.raises(ValueError, match=error):
        load_task(package(tmp_path, data))


def test_basis_required_and_duplicate_yaml_rejected(tmp_path):
    data = task_data()
    del data["conditions"][0]["basis"]
    directory = package(tmp_path, data)
    with pytest.raises(ValueError, match="basis"):
        load_task(directory)
    with (directory / "task.yaml").open("a", encoding="utf-8") as f:
        f.write("draft: true\n")
    with pytest.raises(ValueError, match="duplicate YAML key"):
        load_task(directory)


def test_legacy_states_optional_stages_and_default_lift(tmp_path):
    data = task_data()
    data["init_states"] = ["shelf_a", {"id": "shelf_b"}]
    del data["stages"]
    carry = next(c for c in data["conditions"] if c["kind"] == "was_carried_into")
    del carry["params"]["min_lift"]
    task = load_task(package(tmp_path, data))
    assert task.init_states == {"shelf_a": None, "shelf_b": None}
    assert task.stages == []
    assert task.conditions["was_carried_into"].params["min_lift"] == 0.01
    changed = task.overridden({"conditions.was_carried_into.params.min_lift": 0.02})
    assert changed.conditions["was_carried_into"].params["min_lift"] == 0.02


def test_fixture_uses_actual_reset_and_ordered_stages():
    task = load_task(TASK_DIR)
    assert task.stages == ["grasped_target", "lifted_target", "was_carried_into", "inside_region"]
    for state, expected in task.init_states.items():
        header, frame, *_ = records(init_state=state, repeat_index=2, attempt=3)
        assert (header["repeat_index"], header["attempt"]) == (2, 3)
        assert header["init_state_hash"] == init_state_hash(frame) == expected
        frame["objects"]["box_a"]["pos"][1] += 0.01
        assert init_state_hash(frame) != expected


def test_formal_package_under_another_name(tmp_path):
    data = task_data()
    data["draft"] = False
    data["id"] = "another_task"
    card = data["case_card"]
    card["source"].update(url="urn:fixture:case", date="2000-01-01")
    card["real_action"] = "构造测试用夹放动作。"
    card["our_changes"] = card["our_changes"].split("TODO")[0]
    task = load_task(package(tmp_path, data))
    assert task.id == "another_task" and not task.draft


@pytest.mark.parametrize("overrides", [
    {"target": "unknown"}, {"success.hold_s": -1}, {"conditions.at_rest.params.max_speed": 0},
    {"conditions.inside_region.params.region": []}, {"wrong.key": 1},
])
def test_invalid_overrides(overrides):
    with pytest.raises(ValueError):
        load_task(TASK_DIR).overridden(overrides)
