"""Fetch the pinned GalaxeaManipSim R1 Lite package and write a fixed-workcell MJCF."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import math
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree as ET


REVISION = "abe7f5161eeaa150e6eaffdf443af5df7f23f356"
REPOSITORY = "https://raw.githubusercontent.com/OpenGalaxea/GalaxeaManipSim"
MODEL = "galaxea_sim/assets/r1_lite"


def fetch(local, upstream):
    if not local.is_file():
        with urlopen(f"{REPOSITORY}/{REVISION}/{upstream}", timeout=45) as response:
            data = response.read()
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(data)


def visual_path(mesh):
    return Path(mesh.attrib["filename"]).with_suffix(".STL").as_posix()


def fetch_bundle(directory):
    fetch(directory / "robot.urdf", f"{MODEL}/robot.urdf")
    urdf = ET.parse(directory / "robot.urdf").getroot()
    visuals = {visual_path(mesh) for mesh in urdf.findall("link/visual/geometry/mesh")}
    collisions = {mesh.attrib["filename"] for mesh in urdf.findall("link/collision/geometry/mesh")}
    files = {path: f"{MODEL}/{path}" for path in visuals | collisions}
    files |= {"LICENSE": "LICENSE", "NOTICE": "NOTICE"}
    with ThreadPoolExecutor(max_workers=12) as executor:
        list(executor.map(lambda item: fetch(directory / item[0], item[1]), files.items()))
    paths = sorted({*files, "robot.urdf"})
    record = [f"{hashlib.sha256((directory / path).read_bytes()).hexdigest()}  {path}\n" for path in paths]
    (directory / "SOURCE.sha256").write_bytes("".join(record).encode())
    return hashlib.sha256((directory / "SOURCE.sha256").read_bytes()).hexdigest()


def numbers(values):
    return " ".join(f"{v:.10g}" for v in values)


def origin(node):
    transform = node.find("origin")
    if transform is None:
        return {}
    fixed = transform.get("xyz", "0 0 0")
    roll, pitch, yaw = (float(a) / 2 for a in transform.get("rpy", "0 0 0").split())
    cr, cp, cy = map(math.cos, (roll, pitch, yaw))
    sr, sp, sy = map(math.sin, (roll, pitch, yaw))
    return {"pos": fixed, "quat": numbers((cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy,
                                          cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy))}


def build(directory):
    urdf = ET.parse(directory / "robot.urdf").getroot()
    model = ET.Element("mujoco", model="galaxea_r1_lite_fixed")
    ET.SubElement(model, "compiler", fusestatic="false")
    asset = ET.SubElement(model, "asset")
    world = ET.SubElement(model, "worldbody")
    actuators = ET.SubElement(model, "actuator")
    equalities = ET.SubElement(model, "equality")
    links = {link.attrib["name"]: link for link in urdf.findall("link")}
    joint_children = {}
    for joint in urdf.findall("joint"):
        joint_children.setdefault(joint.find("parent").attrib["link"], []).append(joint)

    def append_link(name, parent, joint=None):
        link = links[name]
        body = ET.SubElement(parent, "body", name=name, **(origin(joint) if joint is not None else {}))
        inertial = link.find("inertial")
        if inertial is not None:
            components = inertial.find("inertia").attrib
            if any(float(a) for a in inertial.find("origin").get("rpy", "0 0 0").split()):
                raise ValueError(f"unexpected rotated inertia for {name}")
            inertia = " ".join(components[key] for key in ("ixx", "iyy", "izz", "ixy", "ixz", "iyz"))
            ET.SubElement(body, "inertial", pos=inertial.find("origin").attrib["xyz"],
                          mass=inertial.find("mass").attrib["value"], fullinertia=inertia)
        if joint is not None and joint.attrib["type"] != "fixed" and not joint.attrib["name"].startswith("torso_"):
            add_servo(body, joint)
        for role in ("visual", "collision"):
            for index, geom in enumerate(link.findall(role)):
                primitive = geom.find("geometry")[0]
                frame = origin(geom)
                label = f"{name}_{role}_{index}"
                visual = role == "visual"
                attrib = {"name": label, "group": "2" if visual else "3",
                          "contype": "0" if visual else "1", "conaffinity": "0" if visual else "1"}
                if visual:
                    dark = any(part in name for part in ("wheel_", "camera_", "D405", "finger_"))
                    attrib["rgba"] = ".18 .19 .20 1" if dark else ".58 .60 .63 1"
                elif "_finger_" in name:
                    attrib["friction"] = "1.5 .01 .001"
                    attrib["condim"] = "4"
                if primitive.tag == "mesh":
                    file = visual_path(primitive) if visual else primitive.attrib["filename"]
                    ET.SubElement(asset, "mesh", name=label, file=file)
                    ET.SubElement(body, "geom", type="mesh", mesh=label, **frame, **attrib)
                elif primitive.tag == "box":
                    half = numbers(float(n) / 2 for n in primitive.attrib["size"].split())
                    ET.SubElement(body, "geom", type="box", size=half, **frame, **attrib)
                else:
                    raise ValueError(f"unsupported geometry {primitive.tag} for {name}")
        for child in joint_children.get(name, ()):
            append_link(child.find("child").attrib["link"], body, child)
        if name in ("left_gripper_link", "right_gripper_link"):
            # TCP is the midpoint of the simulator's two box-shaped grip pads.
            ET.SubElement(body, "body", name=f"{name}_tcp", pos=".03689 0 0")

    def add_servo(body, joint):
        name = joint.attrib["name"]
        hinge = joint.attrib["type"] == "revolute"
        limit = joint.find("limit").attrib
        lo, hi = (float(limit[key]) for key in ("lower", "upper"))
        interval = numbers(map(math.degrees, (lo, hi))) if hinge else numbers((lo, hi))
        effort = limit["effort"]
        ET.SubElement(body, "joint", name=name, type="hinge" if hinge else "slide", range=interval,
                      axis=joint.find("axis").attrib["xyz"], damping="1.0" if hinge else "4.0",
                      armature=".025" if hinge else ".003")
        if name.endswith("gripper_finger_joint2"):
            ET.SubElement(equalities, "joint", joint1=name, joint2=name[:-1] + "1", polycoef="0 -1 0 0 0",
                          solref=".008 1", solimp=".95 .99 .001")
        else:
            kp, kv = ("730", "28") if hinge else ("1800", "11")
            ET.SubElement(actuators, "position", name=name, joint=name, kp=kp, kv=kv,
                          ctrlrange=interval, forcerange=f"-{effort} {effort}")

    append_link("base_link", world)
    ET.indent(model)
    path = directory / "r1_lite_fixed.xml"
    ET.ElementTree(model).write(path, encoding="utf-8", xml_declaration=True)
    print(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fetch", action="store_true", help="download pinned upstream URDF and meshes first")
    args = parser.parse_args()
    if args.fetch:
        print("Source bundle SHA-256:", fetch_bundle(args.directory))
    build(args.directory)
