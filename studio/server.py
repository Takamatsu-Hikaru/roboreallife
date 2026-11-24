"""RoboRealLife studio: a local, read-only viewer for runs, episodes, assets and realism comparisons.

    .venv/Scripts/python -m studio.server            # then open http://127.0.0.1:8765

Reads out/studio/runs (pulled from Moore by tools/studio_sync.ps1), the repository's assets/, the
reference photos in out/refs/<scene>/ and renders in out/panorama/<task>/. It never runs a
simulation and never writes into the repository; the two "sync" buttons call tools/studio_sync.ps1.
"""

import json
import mimetypes
import subprocess
import sys
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import yaml

REPO = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
RUNS = REPO / "out" / "studio" / "runs"
COMPARE = Path(__file__).resolve().parent / "compare.yaml"
SYNC = REPO / "tools" / "studio_sync.ps1"
# Readable roots for /files/<root>/...
ROOTS = {"runs": RUNS, "assets": REPO / "assets", "refs": REPO / "out" / "refs",
         "panorama": REPO / "out" / "panorama", "render": REPO / "out" / "render", "quality": REPO / "out" / "quality"}


def _json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def runs():
    """Every run directory, newest first; index lines and manifests win over guesses."""
    indexed = {}
    for line in (RUNS / "index.jsonl").read_text(encoding="utf-8").splitlines() if (RUNS / "index.jsonl").exists() else []:
        if line.strip():
            row = json.loads(line)
            indexed[row["run_id"]] = row
    rows = []
    for directory in sorted(p for p in RUNS.iterdir() if p.is_dir()) if RUNS.exists() else []:
        report = _json(directory / "report.json")
        if report is None:
            continue
        manifest = _json(directory / "manifest.json", {})
        row = dict(indexed.get(directory.name, {}))
        row.setdefault("run_id", directory.name)
        row.setdefault("task", report.get("task_id"))
        row.setdefault("task_version", report.get("task_version"))
        row.setdefault("judge", report.get("judge_version"))
        row.setdefault("groups", [dict(group=g["group"], n=g["n"], success_rate=g.get("success_rate"))
                                  for g in report.get("groups", [])])
        row["level"] = (manifest.get("task") or {}).get("level")
        row["has_manifest"] = bool(manifest)
        row["backfilled"] = manifest.get("backfilled", False)
        row["created_utc"] = row.get("created_utc") or manifest.get("created_utc")
        row["subject"] = row.get("subject") or (row["groups"][0]["group"][-1] if row["groups"] else None)
        rows.append(row)
    return sorted(rows, key=lambda r: r.get("created_utc") or "", reverse=True)


def run_detail(run_id):
    directory = RUNS / run_id
    report = _json(directory / "report.json", {})
    episodes = []
    for episode in sorted((directory / "traces").glob("*/online-verdict.json")):
        verdict = _json(episode)
        timing = _json(episode.with_name("timing.json"), {})
        parts = episode.parent.name.split("__")
        episodes.append(dict(episode_id=episode.parent.name, init_state=parts[3] if len(parts) > 4 else None,
                             repeat=parts[4] if len(parts) > 4 else None, success=verdict.get("success"),
                             valid=verdict.get("valid"), reason=verdict.get("reason"),
                             success_time=verdict.get("success_time"), stage=verdict.get("stage_reached"),
                             decisions=timing.get("n_decisions"), wall_s=timing.get("wall_s"),
                             false_at_end=sorted(k for k, c in verdict.get("conditions", {}).items() if not c.get("at_end")),
                             has_replay=(episode.parent / "replay.json").exists()))
    return dict(run_id=run_id, manifest=_json(directory / "manifest.json", {}), stages=report.get("stages"),
                groups=report.get("groups", []), episodes=episodes)


def episode_detail(run_id, episode_id):
    directory = RUNS / run_id / "traces" / episode_id
    return dict(run_id=run_id, episode_id=episode_id, verdict=_json(directory / "online-verdict.json"),
                timeline=_json(directory / "timeline.json"), timing=_json(directory / "timing.json"),
                replay=_json(directory / "replay.json"))


def assets():
    libraries = {}
    for meta_path in sorted((REPO / "assets").glob("*/*/meta.yaml")):
        folder = meta_path.parent
        try:
            meta = yaml.safe_load(meta_path.read_bytes())
        except yaml.YAMLError:
            continue
        check = _json(folder / "check.json")
        physics = _json(folder / "physics.json")
        libraries.setdefault(folder.parent.name, []).append(dict(
            id=folder.name, library=folder.parent.name, meta={k: v for k, v in meta.items() if k != "sha256"},
            thumbnail=f"/files/assets/{folder.parent.name}/{folder.name}/thumbnail.png" if (folder / "thumbnail.png").exists() else None,
            check=check, physics=physics))
    return libraries


def compare():
    config = yaml.safe_load(COMPARE.read_text(encoding="utf-8")) if COMPARE.exists() else {}
    scenes = []
    for scene in config.get("scenes", []):
        def listing(root, sub):
            folder = ROOTS[root] / sub
            return [f"/files/{root}/{sub}/{p.name}" for p in sorted(folder.glob("*"))
                    if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")] if folder.exists() else []
        real = [img for spec in scene.get("real", []) for img in listing(*spec.split("/", 1))]
        sim = [img for spec in scene.get("sim", []) for img in listing(*spec.split("/", 1))]
        notes = {}
        index = REPO / scene["notes"] if scene.get("notes") else None
        if index and index.exists():
            for line in index.read_text(encoding="utf-8").splitlines():
                cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
                if len(cells) >= 2 and "." in cells[0] and " " not in cells[0]:
                    notes[cells[0]] = cells[1]
        scenes.append(dict(id=scene["id"], title=scene.get("title", scene["id"]), real=real, sim=sim,
                           pairs=scene.get("pairs", []), notes=notes))
    return scenes


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, body, status=HTTPStatus.OK, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except ConnectionError:  # the browser navigated away mid-transfer
            pass

    def _file(self, path):
        if not path.is_file():
            return self._send({"error": "not found"}, HTTPStatus.NOT_FOUND)
        self._send(path.read_bytes(), ctype=mimetypes.guess_type(path.name)[0] or "application/octet-stream")

    def do_GET(self):
        parts = [unquote(p) for p in urlparse(self.path).path.split("/") if p]
        if any(p in ("..", ".") or "\\" in p for p in parts):
            return self._send({"error": "bad path"}, HTTPStatus.BAD_REQUEST)
        if not parts:
            return self._file(STATIC / "index.html")
        head, rest = parts[0], parts[1:]
        if head == "static":
            return self._file(STATIC.joinpath(*rest))
        if head == "files" and rest and rest[0] in ROOTS:
            return self._file(ROOTS[rest[0]].joinpath(*rest[1:]))
        if head == "api":
            route = rest[0] if rest else ""
            if route == "runs":
                return self._send(runs())
            if route == "run" and len(rest) == 2:
                return self._send(run_detail(rest[1]))
            if route == "episode" and len(rest) == 3:
                return self._send(episode_detail(rest[1], rest[2]))
            if route == "assets":
                return self._send(assets())
            if route == "compare":
                return self._send(compare())
        return self._send({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self):
        parts = [unquote(p) for p in urlparse(self.path).path.split("/") if p]
        if parts[:2] == ["api", "sync"]:
            extra = ["-Run", parts[2], "-Episode", parts[3]] if len(parts) == 4 else []
            if extra and any(not all(c.isalnum() or c in "_.%-" for c in x) for x in parts[2:]):
                return self._send({"error": "bad name"}, HTTPStatus.BAD_REQUEST)
            result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SYNC), *extra],
                                    capture_output=True, text=True, timeout=600)
            ok = result.returncode == 0
            return self._send({"ok": ok, "log": (result.stdout + result.stderr)[-2000:]},
                              HTTPStatus.OK if ok else HTTPStatus.BAD_GATEWAY)
        return self._send({"error": "not found"}, HTTPStatus.NOT_FOUND)


class Server(ThreadingHTTPServer):
    request_queue_size = 64  # pages load dozens of thumbnails at once
    daemon_threads = True


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    server = Server(("127.0.0.1", port), Handler)
    print(f"studio on http://127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
