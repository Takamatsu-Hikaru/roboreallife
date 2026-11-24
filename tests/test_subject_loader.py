from rrl.subjects.loader import subject_factory


def test_copied_tasks_load_their_own_relative_subject_dependencies(tmp_path):
    for name in ("first", "second"):
        task = tmp_path / name
        wrong = task / "wrong"
        wrong.mkdir(parents=True)
        (task / "solutions.yaml").write_text("choice: {entrypoint: 'wrong/choice.py:Choice'}")
        (task / "reference.py").write_text(f"VALUE = {name!r}")
        (wrong / "choice.py").write_text(
            "from rrl.subjects.scripted import Scripted\n"
            "from ..reference import VALUE\n"
            "class Choice(Scripted):\n"
            "    name = 'choice'\n"
            "    def act(self, observation):\n"
            "        return VALUE\n"
        )
        assert subject_factory(task, "choice")().act({}) == name
