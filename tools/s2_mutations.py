"""Challenge the admission CLI with isolated, single-defect task packages."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

import yaml

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {"basis": "basis", "carried": "anti_cheat", "mass": "physics",
            "stale_hash": "reset", "unreachable": "reference", "input": "input"}


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def save_task(pkg, task):
    (pkg / "task.yaml").write_text(yaml.safe_dump(task, allow_unicode=True, sort_keys=False),
                                   encoding="utf-8")


def fingerprint(pkg):
    digest = hashlib.sha256()
    for path in sorted(p for p in pkg.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        digest.update(path.relative_to(pkg).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def change_mass(pkg, task, name):
    source = ROOT / task["scene"]["ref"]
    xml = ET.parse(source)
    body = next(body for body in xml.iter("body") if body.get("name") == name)
    geom, = [g for g in body.findall("geom") if float(g.get("mass", "0")) > 0]
    old = float(geom.get("mass"))
    geom.set("mass", str(old * 1.5))
    # External assets must resolve at the original location when the fixture moves.
    for asset in xml.iterfind("asset/*[@file]"):
        asset.set("file", str((source.parent / asset.get("file")).resolve()))
    destination = pkg / "changed-scene.xml"
    xml.write(destination, encoding="utf-8", xml_declaration=True)
    task["scene"]["ref"] = str(destination.resolve())
    save_task(pkg, task)
    return {"object": name, "geom": geom.get("name"), "old_kg": old, "new_kg": old * 1.5}


def edit_state(pkg, task, kind, xyz=None):
    from rrl.sim.env import Env

    env = Env(pkg)
    manifest = json.loads(env.manifest_path.read_text(encoding="utf-8"))
    pins = task["init_states"]
    details = {}
    if kind == "stale_hash":
        pins = [pins[-2] if len(pins) > 1 else pins[-1]]
    elif kind == "unreachable":
        pins = pins[-1:]
    for pin in pins:
        entry = manifest[pin["id"]]
        if kind != "mass":
            name = task["target"]
            joint = env.model.body(name).jntadr[0]
            start = env.model.jnt_qposadr[joint]
            old = entry["objects"][name][:3]
            new = xyz if kind == "unreachable" else [old[0] + 0.003, *old[1:]]
            entry["qpos"][start:start + 3] = new
            entry["objects"][name][:3] = new
            details.update(state=pin["id"], object=name, old_xyz=old, new_xyz=new)
        actual = env._restore(entry)
        if kind == "stale_hash":
            if actual == pin["hash"]:
                raise ValueError("pose change did not alter reset digest")
            details.update(pinned=pin["hash"], actual=actual)
        else:
            # Re-pin the derivatives of the single physical change so independent
            # checks see its physical outcome instead of an obsolete reset hash.
            pin["hash"] = entry["hash"] = actual
    env.manifest_path.write_text(json.dumps(manifest, allow_nan=False), encoding="utf-8")
    save_task(pkg, task)
    return details


def mutate(pkg, kind):
    task = yaml.safe_load((pkg / "task.yaml").read_text(encoding="utf-8"))
    cfg = yaml.safe_load((pkg / "mutations.yaml").read_text(encoding="utf-8"))
    if kind == "mass":
        detail = change_mass(pkg, task, cfg["mass_object"])
        edit_state(pkg, task, kind)
        return detail
    if kind in ("stale_hash", "unreachable"):
        return edit_state(pkg, task, kind, cfg["unreachable_xyz"])
    if kind == "input":
        return {"suffix": "字"}
    if kind == "basis":
        row = task["conditions"][0]
        row["basis"] = "入库变异专用的无出处引文"
        detail = {"condition": row["name"], "basis": row["basis"]}
    else:
        name = cfg["carried"]
        task["conditions"] = [row for row in task["conditions"] if row["name"] != name]
        task["success"]["all"].remove(name)
        task["stages"] = [stage for stage in task["stages"] if stage != name]
        for wrong in task["wrong_solutions"]:
            wrong["expected_failures"] = [n for n in wrong["expected_failures"] if n != name]
        detail = {"removed": name}
    save_task(pkg, task)
    return detail


def witness(admission, rows, kind, detail):
    """Match the damaged field or a real scored episode, not just a red check."""
    for row in rows:
        if row["ok"]:
            continue
        if kind == "basis" and row.get("basis") == detail["basis"] and row.get("field") is None:
            return row
        if kind == "mass" and row.get("object") == detail["object"] and "mass_kg" in row.get("failed", []):
            return {key: row[key] for key in ("object", "expected", "actual", "failed")}
        if kind == "stale_hash" and row.get("state") == detail["state"] and "hash mismatch" in row.get("error", ""):
            return row
        if kind == "input" and (row.get("probe") == "normal" and row.get("mismatch") == [0]
                                and row.get("received") == row["expected"] + detail["suffix"]):
            return {key: row[key] for key in ("probe", "expected", "received", "trace", "reason", "mismatch")}
        if kind in ("carried", "unreachable") and row.get("trace"):
            path = admission / row["trace"]
            verdict = json.loads(path.with_name("online-verdict.json").read_text(encoding="utf-8"))
            if (verdict["valid"] and verdict["success"] == (kind == "carried")
                    and (kind == "carried" or row.get("state") == detail["state"])):
                return {"trace": row["trace"], "success": verdict["success"], "valid": True, "reason": verdict["reason"]}
    return {}


def run_case(task, out, workers, kind):
    directory = out / kind
    directory.mkdir(parents=True)
    # Keep scratch on the project's filesystem; a shared node's system disk can be tiny.
    with tempfile.TemporaryDirectory(prefix="task-", dir=directory) as temp:
        pkg = shutil.copytree(task, Path(temp) / task.name, ignore=shutil.ignore_patterns("__pycache__"))
        source_sha256 = fingerprint(pkg)
        detail = mutate(pkg, kind)
        cmd = [sys.executable, "-m", "rrl", "admit", "--task", str(pkg), "-o",
               str(directory / "admission"), "--workers", str(workers)]
        if kind == "input":
            cmd += ["--instruction-suffix", detail["suffix"]]
        with (directory / "cli.log").open("w", encoding="utf-8") as log:
            rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT).returncode
        report_path = directory / "admission" / "report.json"
        report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
        actual = [name for name, check in report.get("checks", {}).items() if check["status"] == "FAIL"]
        check = report.get("checks", {}).get(EXPECTED[kind], {})
        evidence = witness(report_path.parent, check.get("rows", []), kind, detail)
        ok = rc == 1 and EXPECTED[kind] in actual and bool(evidence)
        result = dict(mutation=kind, expected=EXPECTED[kind], actual=actual, exit_code=rc,
                      ok=ok, source_package_sha256=source_sha256, change=detail,
                      witness=evidence, report=f"{kind}/admission/report.json")
    dump(directory / "result.json", result)
    print(f"{kind}: {'PASS' if ok else 'FAIL'} expected={EXPECTED[kind]} actual={actual}", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("-o", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4, help="admission workers per mutation")
    parser.add_argument("--jobs", type=int, default=1, help="mutations to run concurrently")
    parser.add_argument("--only", choices=EXPECTED, nargs="+", default=list(EXPECTED))
    args = parser.parse_args()
    dest = args.o.resolve()
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(lambda kind: run_case(args.task.resolve(), dest, args.workers, kind), args.only))
    dump(dest / "mutations.json", rows)
    lines = ["# 入库变异测试", "", "| 变异 | 预期失败项 | 实际失败项 | 检出 |", "|---|---|---|---|"]
    lines.extend(f"| [{r['mutation']}]({r['report']}) | {r['expected']} | {', '.join(r['actual'])} "
                 f"| {'PASS' if r['ok'] else 'FAIL'} |" for r in rows)
    (dest / "mutations.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if all(row["ok"] for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
