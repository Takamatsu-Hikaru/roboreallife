"""Resolve built-in subjects and executable recipes in a trusted task package."""

from hashlib import sha256
from importlib import import_module
from importlib.machinery import ModuleSpec
from importlib.util import module_from_spec
from pathlib import Path
import sys

import yaml

from rrl.schema import check
from . import Subject
from .scripted import SUBJECTS, Scripted


def subject_factory(task_dir, name):
    if name.startswith("program:"):
        # A candidate's submission directory outside the task package, run as its own process that
        # only sees observations (rrl/subjects/program.py). Never bound to the environment.
        from functools import partial
        from .program import Program
        directory = Path(name.partition(":")[2]).resolve()
        check((directory / "program.yaml").is_file(), f"{name}: no program.yaml in {directory}")
        return partial(Program, directory)
    root = Path(task_dir).resolve()
    if name.endswith(".py"):
        module = task_module(root, name)
        classes = [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, Scripted)
                   and v is not Scripted and (v.__module__ == module.__name__ or v.name == Path(name).stem)]
        check(len(classes) == 1, f"{name}: expected one scripted policy or an explicit recipe")
        return classes[0]
    filename, sep, anchor = name.partition("#")
    recipes_path = (root / (filename if sep else "solutions.yaml")).resolve()
    check(recipes_path.is_relative_to(root), "solution recipe outside package")
    if sep:
        name = anchor
    recipes = yaml.safe_load(recipes_path.read_text(encoding="utf-8")) if recipes_path.exists() else {}
    recipe = recipes.get(name, {})
    if "entrypoint" not in recipe:
        builtin = recipe.get("subject", name)
        available = ", ".join(sorted(SUBJECTS.keys() | recipes.keys()))
        check(builtin in SUBJECTS, f"unknown subject {name!r} (available: {available})")
        return SUBJECTS[builtin]

    filename, separator, class_name = recipe["entrypoint"].partition(":")
    check(separator and class_name.isidentifier(), f"invalid subject entrypoint: {recipe['entrypoint']}")
    module = task_module(root, filename)
    factory = getattr(module, class_name, None)
    check(isinstance(factory, type) and issubclass(factory, Subject) and factory.name == name,
          f"{name}: expected a Subject class with a matching subject name")
    return factory


def task_module(task_dir, filename):
    root = Path(task_dir).resolve()
    path = (root / filename).resolve()
    check(not Path(filename).is_absolute() and path.is_relative_to(root) and path.is_file()
          and path.suffix == ".py", f"invalid task module: {filename}")
    # Package-relative imports keep wrong solutions paired with the reference
    # in the selected task directory, including a copied or renamed package.
    parts = path.relative_to(root).with_suffix("").parts
    check(all(part.isidentifier() for part in parts), "invalid subject module path")
    package = "_rrl_task_" + sha256(str(root).encode()).hexdigest()
    if package not in sys.modules:
        spec = ModuleSpec(package, loader=None, is_package=True)
        spec.submodule_search_locations = [str(root)]
        sys.modules[package] = module_from_spec(spec)
    return import_module(".".join([package, *parts]))
