"""Regenerate a task's MuJoCo manifest and pin its reset hashes in task.yaml."""

import argparse
import json
from pathlib import Path

import yaml

from rrl.sim.env import generate_manifest


def freeze(directory):
    path = directory / "task.yaml"
    source = path.read_text(encoding="utf-8")
    # Replace only this YAML node; retain card wording, comments and formatting.
    key, states = next((k, v) for k, v in yaml.compose(source).value if k.value == "init_states")
    # Keep each state's per-state bindings (bind: {...}); only the hash is (re)written.
    binds = {}
    for row in yaml.safe_load(source)["init_states"]:
        if isinstance(row, dict) and "bind" in row:
            binds[row["id"]] = row["bind"]
    manifest = generate_manifest(directory)
    lines = []
    for k, entry in manifest.items():
        bind = (", bind: " + json.dumps(binds[k], ensure_ascii=False)) if k in binds else ""
        lines.append(f'  - {{id: {json.dumps(k)}, hash: "{entry["hash"]}"{bind}}}')
    start = source.index(":", key.end_mark.index) + 1
    end = states.end_mark.index if states.flow_style else states.value[-1].end_mark.index
    path.write_text(source[:start] + "\n" + "\n".join(lines) + "\n" + source[end:].lstrip("\n"),
                    encoding="utf-8")
    print(f"Frozen {len(manifest)} initial states in {directory}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    freeze(parser.parse_args().task)
