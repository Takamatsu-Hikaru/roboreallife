"""Load a versioned task package and validate references before scoring."""

from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from rrl.judge.predicates import PREDICATES
from rrl.schema import CONTROL_MODES, check, integer, mapping, number, string, strings, vector
from .basis import concordance


class _TaskLoader(yaml.SafeLoader):
    """Make repeated YAML fields an error instead of silently replacing a value."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        values = super().construct_mapping(node, deep=deep)
        check(len(values) == len(node.value), f"duplicate YAML key near {node.start_mark}")
        return values


def _yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as source:
        return mapping(yaml.load(source, Loader=_TaskLoader), str(path))


def _scene(settings: dict) -> dict:
    """Load shared scene geometry for both the offline judge and live simulator."""
    if "config" not in settings:
        return settings
    root = Path(__file__).resolve().parents[2]
    config = (root / string(settings["config"], "scene.config")).resolve()
    check(config.is_relative_to(root), "scene.config outside repository")
    base = _yaml(config)
    scene = base | settings
    if "cameras" in settings:
        mounts = base.get("cameras", {})
        scene["cameras"] = {k: mounts.get(k, {}) | v for k, v in settings["cameras"].items()}
    return scene


@dataclass
class Condition:
    kind: str
    params: dict
    basis: str


@dataclass
class Task:
    id: str
    version: str
    draft: bool
    case_card: dict
    scene_ref: str
    regions: dict
    init_states: dict[str, str | None]
    instruction: str
    half_extents: dict[str, list[float]]
    target: str
    conditions: dict[str, Condition]
    required: list[str]
    stages: list[str]
    hold_s: float
    control_modes: list[str]
    budget: dict
    reference_solution: str
    wrong_solutions: list[dict]
    scene: dict
    # Collision envelope per object: "box" (default) or "cylinder" (axis = the body's +Z).
    shapes: dict[str, str] = field(default_factory=dict)
    # Difficulty ladder (D19): L1 single step, L2 variation, L3 dynamic or long-horizon, L4 exceptions.
    level: str | None = "L1"
    # Per initial state: values for "$name" placeholders in condition params, and optionally the
    # target ("$target"). Lets one task vary what is asked, e.g. which lane is empty.
    bindings: dict[str, dict] = field(default_factory=dict)
    # Workflow tracks can organize tasks by capabilities without assigning a difficulty rung.
    track: str | None = None

    def for_state(self, init_state: str) -> "Task":
        """The task as scored for one initial state: placeholders replaced by its bindings."""
        bind = self.bindings.get(init_state)
        if not bind:
            return self
        copy = deepcopy(self)
        copy.target = bind.get("target", copy.target)
        def substitute(value):
            if isinstance(value, str) and value.startswith("$") and value != "$target":
                return bind[value[1:]]
            if isinstance(value, list):
                return [substitute(item) for item in value]
            return value

        for condition in copy.conditions.values():
            condition.params = {key: substitute(value) for key, value in condition.params.items()}
        copy.bindings = {}
        copy.validate_scoring()
        return copy

    def validate_scoring(self) -> None:
        for state, bind in self.bindings.items():
            check(state in self.init_states, f"bindings: unknown init state {state}")
            check("target" not in bind or bind["target"] in self.half_extents, f"bindings.{state}: unknown target")
        placeholders = {item[1:] for c in self.conditions.values() for v in c.params.values()
                        for item in (v if isinstance(v, list) else [v])
                        if isinstance(item, str) and item.startswith("$") and item != "$target"}
        for name in placeholders:
            check(all(name in self.bindings.get(s, {}) for s in self.init_states),
                  f"${name}: every init state must bind it")
            for state in self.init_states:
                value = self.bindings[state][name]
                check(value in self.regions or value in self.half_extents, f"bindings.{state}.{name}: unknown region or object")
        self._validate_concrete(placeholders)

    def _validate_concrete(self, placeholders) -> None:
        check(self.target in self.half_extents, "target: unknown object")
        check(number(self.hold_s, "hold_s") >= 0, "hold_s must be nonnegative")
        integer(self.budget.get("max_decisions"), "max_decisions")
        for key in ("max_sim_s", "max_cost_usd"):
            check(number(self.budget.get(key), key) >= 0, f"{key} must be nonnegative")
        for name, condition in self.conditions.items():
            kind, params = condition.kind, condition.params
            check(kind in PREDICATES, f"{name}: unknown kind {kind}")
            check(set(params) == set(PREDICATES[kind][1]), f"{name}: invalid params for {kind}")
            if kind == "placed_in_order":
                check(isinstance(params["objects"], list) and isinstance(params["surfaces"], list)
                      and len(params["objects"]) == len(params["surfaces"]),
                      f"{name}: expected one object per support")
            for key, value in params.items():
                label = f"{name}.params.{key}"
                if isinstance(value, str) and value[1:] in placeholders:
                    continue  # checked per init state above
                if key in ("movable", "objects"):
                    check(isinstance(value, list) and value and all(isinstance(v, str) and
                          (v == "$target" or v in self.half_extents or (v.startswith("$") and v[1:] in placeholders))
                          for v in value),
                          f"{label}: expected a list of known objects")
                    continue
                if key == "surfaces":
                    names = _names(value, label)
                    check(all(v in self.regions for v in names), f"{label}: unknown surfaces")
                    continue
                if key == "by":           # never_touched: other objects and/or "robot"
                    check(isinstance(value, list) and value and all(v in ("$target", "robot") or v in self.half_extents
                                                                    for v in value),
                          f"{label}: expected a list of known objects or 'robot'")
                    continue
                if key in ("object", "grasped"):
                    string(value, label)
                    check(value == "$target" or value in self.half_extents, f"{label}: unknown object")
                elif key in ("region", "surface"):
                    string(value, label)
                    check(value in self.regions, f"{label}: unknown region")
                else:
                    threshold = number(value, label)
                    check(threshold >= 0 if key == "margin" else threshold > 0, f"{label}: invalid threshold")

    def overridden(self, changes: dict) -> "Task":
        copy = deepcopy(self)
        for key, value in changes.items():
            path = key.split(".")
            if key == "target":
                copy.target = string(value, key)
            elif key == "success.hold_s":
                copy.hold_s = value
            elif len(path) == 2 and path[0] == "budget" and path[1] in copy.budget:
                copy.budget[path[1]] = value
            elif (len(path) == 4 and path[0] == "conditions" and path[2] == "params"
                  and path[1] in copy.conditions and path[3] in copy.conditions[path[1]].params):
                copy.conditions[path[1]].params[path[3]] = value
            else:
                raise ValueError(f"unknown override: {key}")
        copy.validate_scoring()
        return copy


def _names(value: object, label: str) -> list[str]:
    names = strings(value, label)
    check(bool(names) and len(set(names)) == len(names), f"{label}: expected distinct names")
    return names


def _rows(value: object, label: str) -> list[dict]:
    check(isinstance(value, list) and bool(value), f"{label}: expected a nonempty list")
    return [mapping(item, label) for item in value]


def _init_states(value: object) -> tuple[dict[str, str | None], dict[str, dict]]:
    check(isinstance(value, list) and value, "init_states: expected a nonempty list")
    states, bindings = {}, {}
    for entry in value:
        row = {"id": entry} if isinstance(entry, str) else mapping(entry, "init_states")
        name = string(row.get("id"), "init_states.id")
        check(name not in states, "init_states: expected distinct ids")
        states[name] = string(row["hash"], "init_states.hash") if "hash" in row else None
        if "bind" in row:
            bindings[name] = {string(k, "bind key"): string(v, f"bind.{k}") for k, v in mapping(row["bind"], "bind").items()}
    return states, bindings


def _solution(directory: Path, path: object, draft: bool) -> str:
    ref = string(path, "solution path")
    if draft and ref.startswith("TODO"):
        return ref
    filename, sep, entry = ref.partition("#")
    target = (directory / filename).resolve()
    check(not Path(filename).is_absolute() and target.is_relative_to(directory.resolve())
          and target.is_file(), f"solution path: missing or outside package: {ref}")
    if sep:
        recipes = _yaml(target)
        check(entry in recipes, f"solution entry missing: {ref}")
    return ref


def load_task(directory: str | Path, *, verify_basis=True) -> Task:
    directory = Path(directory)
    data = _yaml(directory / "task.yaml")
    task_id = string(data.get("id"), "id")
    check(Path(task_id).name == task_id and task_id not in (".", ".."), "invalid task id")
    version = string(data.get("version"), "version")
    draft = data.get("draft")
    check(type(draft) is bool, "draft: expected boolean")
    check(draft or "TODO" not in str(data).upper(), "formal task contains TODO")
    card = mapping(data.get("case_card"), "case_card")
    source = mapping(card.get("source"), "case_card.source")
    for field in ("company", "product", "url", "date"):
        string(source.get(field), f"source.{field}")
    level = string(card.get("evidence_level"), "evidence_level")
    check(level in ("demo", "pilot", "deployment", "scaled"), "unknown evidence_level")
    instruction = string(data.get("instruction"), "instruction")
    for field in ("real_action", "work_unit", "our_changes"):
        string(card.get(field), field)
    scene = _scene(mapping(data.get("scene"), "scene"))
    regions = mapping(scene.get("regions"), "regions")
    for name, bounds in regions.items():
        string(name, "region name")
        box = mapping(bounds, name)
        lo, hi = (vector(box.get(k), 3, f"{name}.{k}") for k in ("min", "max"))
        check(all(a <= b for a, b in zip(lo, hi)), f"{name}: inverted bounds")
    sizes, shapes = {}, {}
    for obj in _rows(data.get("objects", scene.get("objects")), "objects"):
        name = string(obj.get("name"), "object.name")
        check(name not in sizes and name not in regions and name != "$target", f"ambiguous object: {name}")
        sizes[name] = vector(obj.get("half_extents"), 3, f"{name}.half_extents")
        check(all(v > 0 for v in sizes[name]), f"{name}: expected positive half extents")
        shapes[name] = string(obj.get("shape", "box"), f"{name}.shape")
        check(shapes[name] in ("box", "cylinder"), f"{name}: shape must be box or cylinder")
        check(shapes[name] == "box" or sizes[name][0] == sizes[name][1], f"{name}: cylinder needs equal x/y half extents")
    conditions = {}
    for row in _rows(data.get("conditions"), "conditions"):
        name = string(row.get("name"), "condition.name")
        check(name not in conditions, f"duplicate condition: {name}")
        basis = row.get("basis", "")
        kind = string(row.get("kind"), "kind")
        params = mapping(row.get("params"), "params")
        if kind in ("was_carried_into", "was_lifted"):
            params.setdefault("min_lift", 0.01)
        conditions[name] = Condition(kind, params, basis)
    if verify_basis:
        for match in concordance(data):
            check(match["ok"], f"{match['condition']}.basis: quote missing from instruction or case_card")
    success = mapping(data.get("success"), "success")
    required = _names(success.get("all"), "success.all")
    check(set(required) <= conditions.keys(), "success.all: unknown condition")
    stages = strings(data.get("stages", []), "stages")
    check(len(set(stages)) == len(stages), "stages: expected distinct names")
    check(set(stages) <= conditions.keys(), "stages: unknown condition")
    modes = _names(data.get("control_modes"), "control_modes")
    check(set(modes) <= set(CONTROL_MODES), "unknown control mode")
    reference = _solution(directory, data.get("reference_solution"), draft)
    wrong = _rows(data.get("wrong_solutions"), "wrong_solutions")
    for row in wrong:
        _solution(directory, row.get("path"), draft)
        names = _names(row.get("expected_failures"), "expected_failures")
        check(set(names) <= set(required), "expected_failures: unknown or optional condition")
    states, bindings = _init_states(data.get("init_states"))
    track = string(data["track"], "track") if "track" in data else None
    difficulty = None if track else "L1"
    if "level" in data:
        difficulty = string(data["level"], "level")
    task = Task(task_id, version, draft, card, string(scene.get("ref"), "scene.ref"), regions,
                states, instruction, sizes,
                string(data.get("target"), "target"), conditions, required, stages, success.get("hold_s"),
                modes, mapping(data.get("budget"), "budget"), reference, wrong, scene, shapes,
                difficulty, bindings, track)
    check(task.level in (None, "L1", "L2", "L3", "L4"), "level must be one of L1, L2, L3, L4")
    task.validate_scoring()
    return task
