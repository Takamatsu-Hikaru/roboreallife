"""Execute declared cases once per admission, retaining normal runner outputs."""

from concurrent.futures import ProcessPoolExecutor
import json
from multiprocessing import get_context
from pathlib import Path
from urllib.parse import quote

from rrl.task import _yaml, load_task


def run_case(task_dir, name, state, out, suffix):
    from rrl.runner import run_episode
    from rrl.subjects.loader import subject_factory
    from rrl.subjects.scripted import Noop

    task = load_task(task_dir, verify_basis=False)  # The concordance has its own verdict.
    if name is None:
        subject = Noop()
        if subject.control_mode not in task.control_modes:
            subject.control_mode = task.control_modes[0]
    else:
        subject = subject_factory(task_dir, name)()
        if (name.partition("#")[2] or name) != subject.name:
            out = out / quote(name, safe="")  # Multiple recipes can point at the same policy.
    path = run_episode(task_dir, subject, state, 0, out, task=task, instruction_suffix=suffix)
    return path, json.loads(path.with_name("online-verdict.json").read_text(encoding="utf-8"))


class Context:
    def __init__(self, args):
        self.task_dir, self.out = args.task.resolve(), args.out_dir.resolve()
        self.task = load_task(self.task_dir, verify_basis=False)
        refs = [self.task.reference_solution, *(r["path"] for r in self.task.wrong_solutions)]
        self.sources = {self.name(ref): ref for ref in refs}
        self.reference = self.name(refs[0])
        self.states = list(self.task.init_states)
        self.recipes = {}
        catalogs = {"solutions.yaml", *(ref.split("#")[0] for ref in refs if "#" in ref)}
        for catalog in sorted(catalogs):
            if (self.task_dir / catalog).is_file():
                for key, recipe in _yaml(self.task_dir / catalog).items():
                    if key in self.recipes:
                        raise ValueError(f"ambiguous recipe: {key} in {catalog}")
                    self.recipes[key] = recipe
                    self.sources.setdefault(key, f"{catalog}#{key}")
        path = self.task_dir / "admission.yaml"
        self.config = _yaml(path) if path.exists() else {}
        self.suffix = args.instruction_suffix
        self.cases = {}

    def link(self, path):
        return Path(path).relative_to(self.out).as_posix()

    @staticmethod
    def name(ref):
        return ref.partition("#")[2] or ref

    def prepare(self, cases, workers):
        cases = list(dict.fromkeys(cases))
        with ProcessPoolExecutor(min(workers, len(cases)), mp_context=get_context("spawn")) as pool:
            for name, state in cases:
                dest = self.out / ("idle" if name is None else "episodes")
                self.cases[name, state] = pool.submit(run_case, self.task_dir, self.sources.get(name, name),
                                                      state, dest, self.suffix)

    def episode(self, name, state):
        return self.cases[name, state].result()
