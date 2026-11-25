"""Build the fixed workcell variant of the licensed Menagerie G1 package on Moore."""

import argparse
import os
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET


def prepare(source, destination):
    model = ET.parse(source / "g1_with_hands.xml")
    # Include resolution uses the model file's directory in a composed scene.
    meshdir = model.find("compiler").attrib.pop("meshdir")
    for mesh in model.findall("asset/mesh[@file]"):
        mesh.set("file", f"{meshdir}/{mesh.get('file')}")
    pelvis = model.find(".//body[@name='pelvis']")
    pelvis.remove(pelvis.find("freejoint"))
    # The upstream keyframe includes the floating-base qpos. The task sets its own ready posture.
    model.getroot().remove(model.find("keyframe"))
    for side, across in (("left", .003), ("right", -.003)):
        wrist = model.find(f".//body[@name='{side}_wrist_yaw_link']")
        ET.SubElement(wrist, "body", name=f"rrl_{side}_hand_tcp", pos=f".12 {across} 0")
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source / meshdir, destination / meshdir, dirs_exist_ok=True)
    shutil.copy2(source / "LICENSE", destination)
    model.write(destination / "g1_workcell.xml", encoding="utf-8")
    return destination / "g1_workcell.xml"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(os.environ["RRL_ROOT"])
    parser.add_argument("--source", type=Path, default=root / "repo-codex-robot-intake/unitree_g1")
    args = parser.parse_args()
    print(prepare(args.source, root / "third_party/unitree_g1_workcell"))


if __name__ == "__main__":
    main()
