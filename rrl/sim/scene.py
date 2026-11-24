"""Assemble the task's fixture and mounted cameras on the external robot MJCF."""

import hashlib
import json
import os
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco
import yaml

from rrl.task import load_task


class Scene:
    def __init__(self, task_dir, *, task=None):
        self.directory = Path(task_dir)
        self.task = task or load_task(self.directory)
        self.scene = self.task.scene
        repo = Path(__file__).resolve().parents[2]
        description = (repo / self.scene["robot"]).read_bytes()
        self.robot = yaml.safe_load(description)
        fixture = repo / self.task.scene_ref
        digest = hashlib.sha256(self.robot["archive_sha256"].encode() + description.replace(b"\r\n", b"\n"))
        digest.update(json.dumps(self.scene, sort_keys=True).encode())
        xml = fixture.read_bytes()
        digest.update(xml.replace(b"\r\n", b"\n"))
        # The fixture's own MJCF uses paths relative to its location; the external
        # robot (including its meshes) is already pinned by its archive SHA-256.
        for filename in sorted({node.attrib["file"] for node in ET.fromstring(xml).iterfind("asset/*[@file]")}):
            with (fixture.parent / filename).open("rb") as source:
                digest.update(hashlib.file_digest(source, "sha256").digest())
        self.asset_version = digest.hexdigest()
        mjcf = Path(os.environ["RRL_ROOT"]) / "third_party" / self.robot["mjcf"]
        assembly = ET.Element("mujoco")
        for source in (mjcf, fixture):
            ET.SubElement(assembly, "include", file=str(source))
        spec = mujoco.MjSpec.from_string(ET.tostring(assembly, encoding="unicode"))
        cameras = self.scene["cameras"]
        for name in cameras:
            mount = self.robot["cameras"][name] | cameras[name].get("mount", {})
            self.robot["cameras"][name] = mount
            spec.body(mount["body"]).add_camera(name=name, pos=mount["pos"], xyaxes=mount["xyaxes"],
                                                fovy=mount["fovy"])
        self.model = spec.compile()
        self.model.vis.global_.offwidth = max(c["width"] for c in cameras.values())
        self.model.vis.global_.offheight = max(c["height"] for c in cameras.values())
        for name in self.task.half_extents:
            self.model.body(name)
        for region, geoms in self.scene["surfaces"].items():
            if region not in self.task.regions:
                raise ValueError(f"undeclared support region: {region}")
            # A support surface is one geom or a list of geoms (e.g. the rollers of a conveyor).
            for geom in geoms if isinstance(geoms, list) else [geoms]:
                self.model.geom(geom)
