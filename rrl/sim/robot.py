"""Robot profile and camera mounts shared by task assembly and model intake."""

import os
from pathlib import Path

import yaml

from rrl.schema import mapping, string


def read_profile(path):
    path = Path(path)
    source = path.read_bytes()
    profile = mapping(yaml.safe_load(source), str(path))
    for field in ("mjcf", "archive_sha256", "base_body"):
        string(profile.get(field), f"{path}: {field}")
    for field in ("arms", "cameras"):
        mapping(profile.get(field), f"{path}: {field}")
    return profile, source


def model_path(profile):
    try:
        root = Path(os.environ["RRL_ROOT"]) / "third_party"
    except KeyError as exc:
        raise ValueError("RRL_ROOT must point to the simulation data directory") from exc
    path = (root / profile["mjcf"]).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"robot MJCF missing: {path}")
    return path


def mount_cameras(spec, profile, cameras):
    for name, config in cameras.items():
        if name not in profile["cameras"]:
            raise ValueError(f"robot profile has no mount for camera {name!r}")
        mount = profile["cameras"][name] | config.get("mount", {})
        body = spec.body(mount["body"])
        if body is None:
            raise ValueError(f"camera {name!r} references missing body {mount['body']!r}")
        profile["cameras"][name] = mount
        body.add_camera(name=name, pos=mount["pos"], xyaxes=mount["xyaxes"], fovy=mount["fovy"])
