from pathlib import Path
from shutil import copytree

import pytest
import yaml

from rrl.task import _yaml, load_task
from rrl.task.basis import concordance


def test_basis_synonym_maps_to_actual_case_field(tmp_path: Path):
    task_dir = copytree(Path(__file__).parent / "fixtures/tasks/pharmacy_fixture_v0", tmp_path / "task")
    path = task_dir / "task.yaml"
    data = _yaml(path)
    condition = data["conditions"][0]
    original = condition["basis"]
    condition["basis"] = "测试声明的同义短语"
    data["basis_synonyms"] = {condition["basis"]: original}
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert load_task(task_dir).conditions[condition["name"]].basis == condition["basis"]
    row = next(concordance(data))
    assert row["basis"] == condition["basis"] and row["quote"] == original and row["field"]
    data["basis_synonyms"][condition["basis"]] = "案例卡和题面都没有这段话"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="quote missing"):
        load_task(task_dir)
    assert not next(concordance(data))["ok"]


def test_two_names_for_one_policy_keep_separate_valid_traces(tmp_path):
    pytest.importorskip("mujoco")
    from rrl.admission.episodes import run_case

    pkg = copytree(Path(__file__).parents[1] / "tasks/smoke_pick_v0", tmp_path / "copy")
    (pkg / "declare_done.py").write_text("from rrl.subjects.scripted import DeclareDone\n")
    (pkg / "other.yaml").write_text("alias: {subject: declare_done}\n")
    directory = tmp_path / "episodes"
    a, va = run_case(pkg, "declare_done.py", "table_a", directory, "")
    b, vb = run_case(pkg, "other.yaml#alias", "table_a", directory, "")
    assert a != b and a.is_file() and b.is_file()
    assert va == vb and va["valid"] and va["reason"] == "subject_done"
