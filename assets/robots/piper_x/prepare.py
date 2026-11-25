"""Convert the pinned AgileX PiPER-X and AGX gripper files into the RRL MuJoCo model."""

import argparse
from collections import defaultdict
import gzip
import math
from pathlib import Path
import shutil
import tarfile
from xml.etree import ElementTree as ET


DAE = {"c": "http://www.collada.org/2005/11/COLLADASchema"}
AGX_PACKAGE = "package://agx_arm_description/agx_arm_urdf/"
XACRO_INCLUDE = "{http://www.ros.org/wiki/xacro}include"
ARM_GAINS = (300, 420, 360, 160, 120, 95)
ARM_DAMPING = (19, 27, 24, 9, 7, 5)
IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def numbers(values):
    return " ".join(f"{value:.10g}" for value in values)


def pose(origin):
    if origin is None:
        return {}
    roll, pitch, yaw = [float(value) / 2 for value in origin.get("rpy", "0 0 0").split()]
    cr, cp, cy = map(math.cos, (roll, pitch, yaw))
    sr, sp, sy = map(math.sin, (roll, pitch, yaw))
    return {
        "pos": origin.get("xyz", "0 0 0"),
        "quat": numbers((cr*cp*cy + sr*sp*sy, sr*cp*cy - cr*sp*sy,
                         cr*sp*cy + sr*cp*sy, cr*cp*sy - sr*sp*cy)),
    }


def groups(path):
    """Read the upstream triangulated metre-space Collada exports and their material colors."""
    root = ET.parse(path).getroot()
    if root.findtext("c:asset/c:up_axis", namespaces=DAE) != "Z_UP":
        raise ValueError(f"{path}: expected Z-up Collada")
    if float(root.find("c:asset/c:unit", DAE).get("meter")) != 1:
        raise ValueError(f"{path}: expected metre-scale Collada")
    scene = root.find("c:library_visual_scenes/c:visual_scene", DAE)
    if scene.find("c:node/c:node", DAE) is not None:
        raise ValueError(f"{path}: expected a flat Collada scene")
    transforms = {}
    for node in scene.findall("c:node", DAE):
        transform = node.findtext("c:matrix", namespaces=DAE)
        matrix = [float(value) for value in transform.split()] if transform else IDENTITY
        for instance in node.findall("c:instance_geometry", DAE):
            transforms[instance.get("url")[1:]] = matrix
    colors = {node.get("id"): node.findtext(".//c:diffuse/c:color", namespaces=DAE)
              for node in root.findall("c:library_effects/c:effect", DAE)}
    materials = {node.get("id"): colors[node.find("c:instance_effect", DAE).get("url")[1:]]
                 for node in root.findall("c:library_materials/c:material", DAE)}
    for geometry in root.findall("c:library_geometries/c:geometry", DAE):
        mesh = geometry.find("c:mesh", DAE)
        matrix = transforms[geometry.get("id")]
        arrays = {}
        for source in mesh.findall("c:source", DAE):
            floats = source.find("c:float_array", DAE).text.split()
            arrays[source.get("id")] = [" ".join(floats[i:i+3]) for i in range(0, len(floats), 3)]
        for vertices in mesh.findall("c:vertices", DAE):
            position = vertices.find("c:input[@semantic='POSITION']", DAE)
            arrays[vertices.get("id")] = arrays[position.get("source")[1:]]
        for triangles in mesh.findall("c:triangles", DAE):
            inputs = {item.get("semantic"): item for item in triangles.findall("c:input", DAE)}
            stride = max(int(item.get("offset")) for item in inputs.values()) + 1
            indices = [int(value) for value in triangles.findtext("c:p", namespaces=DAE).split()]
            vertex, normal = inputs["VERTEX"], inputs["NORMAL"]
            yield (materials[triangles.get("material")],
                   transform_points(arrays[vertex.get("source")[1:]], matrix),
                   transform_points(arrays[normal.get("source")[1:]], matrix, normals=True),
                   indices[int(vertex.get("offset"))::stride],
                   indices[int(normal.get("offset"))::stride])


def transform_points(points, matrix, *, normals=False):
    if matrix == IDENTITY:
        return points
    result = []
    for point in points:
        coordinates = [float(value) for value in point.split()]
        transformed = [sum(matrix[row+j] * value for j, value in enumerate(coordinates))
                       for row in (0, 4, 8)]
        if normals:
            length = math.hypot(*transformed)
            transformed = [value/length for value in transformed] if length else coordinates
        else:
            transformed = [value + axis for value, axis in zip(transformed, matrix[3:12:4], strict=True)]
        result.append(numbers(transformed))
    return result


def visual_meshes(source, destination, prefix):
    by_color = defaultdict(list)
    for rgba, vertices, normals, vertex_ids, normal_ids in groups(source):
        by_color[rgba].append((vertices, normals, vertex_ids, normal_ids))
    for index, (rgba, components) in enumerate(by_color.items()):
        stem = f"{prefix}_visual_{index}"
        with (destination / f"{stem}.obj").open("w", encoding="ascii", newline="\n") as obj:
            vertex_offset, normal_offset = 1, 1
            for vertices, normals, vertex_ids, normal_ids in components:
                obj.writelines(f"v {position}\n" for position in vertices)
                obj.writelines(f"vn {normal}\n" for normal in normals)
                for i in range(0, len(vertex_ids), 3):
                    corners = " ".join(f"{v+vertex_offset}//{n+normal_offset}"
                                       for v, n in zip(vertex_ids[i:i+3], normal_ids[i:i+3], strict=True))
                    obj.write(f"f {corners}\n")
                vertex_offset += len(vertices)
                normal_offset += len(normals)
        yield stem, rgba


def import_urdf(source):
    arm_dir = source / "piper_x" / "urdf"
    arm = ET.parse(arm_dir / "piper_x_description.urdf").getroot()
    tool = ET.parse(arm_dir / "piper_x_with_gripper_description.xacro").getroot()
    arm.extend(node for node in tool if node.tag != XACRO_INCLUDE)
    return arm


def prepare(source, destination):
    urdf = import_urdf(source)
    meshes = destination / "meshes"
    meshes.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / "LICENSE", destination / "LICENSE")
    root = ET.Element("mujoco", model="agilex_piper_x")
    ET.SubElement(root, "compiler", angle="radian", fusestatic="false")
    assets = ET.SubElement(root, "asset")
    world = ET.SubElement(root, "worldbody")
    contacts = ET.SubElement(root, "contact")
    equality = ET.SubElement(root, "equality")
    actuators = ET.SubElement(root, "actuator")
    links = {node.get("name"): node for node in urdf.findall("link")}
    joints = defaultdict(list)
    for joint in urdf.findall("joint"):
        joints[joint.find("parent").get("link")].append(joint)

    def add_link(parent, name, joint):
        link = links[name]
        body = ET.SubElement(parent, "body", name=name, **pose(joint.find("origin")))
        inertia = link.find("inertial")
        if inertia is not None:
            tensor = inertia.find("inertia")
            origin = inertia.find("origin")
            if any(float(angle) for angle in origin.get("rpy", "0 0 0").split()):
                raise ValueError(f"{name}: inertia axes require a rotation")
            ET.SubElement(body, "inertial", pos=origin.get("xyz"), mass=inertia.find("mass").get("value"),
                          fullinertia=" ".join(tensor.get(axis) for axis in ("ixx", "iyy", "izz", "ixy", "ixz", "iyz")))
        kind = joint.get("type")
        if kind != "fixed":
            axis, limit = joint.find("axis").get("xyz"), joint.find("limit")
            name_joint = joint.get("name")
            lo, hi = limit.get("lower"), limit.get("upper")
            hinge = kind == "revolute"
            ET.SubElement(body, "joint", name=name_joint, type="hinge" if hinge else "slide",
                          axis=axis, range=f"{lo} {hi}", damping=".25" if hinge else "1",
                          armature=".015" if hinge else ".002")
            if hinge or name_joint == "gripper_joint1":
                kp, kv = (850, 7) if not hinge else (ARM_GAINS[int(name_joint[-1])-1],
                                                      ARM_DAMPING[int(name_joint[-1])-1])
                effort = limit.get("effort")
                ET.SubElement(actuators, "position", name=name_joint, joint=name_joint,
                              kp=str(kp), kv=str(kv), ctrlrange=f"{lo} {hi}", forcerange=f"-{effort} {effort}")
        for i, visual in enumerate(link.findall("visual")):
            mesh = visual.find("geometry/mesh").get("filename")
            for stem, rgba in visual_meshes(source / mesh.removeprefix(AGX_PACKAGE), meshes, f"{name}_{i}"):
                ET.SubElement(assets, "mesh", name=stem, file=f"meshes/{stem}.obj", inertia="shell")
                ET.SubElement(body, "geom", name=stem, type="mesh", mesh=stem,
                              rgba=rgba, group="2", contype="0", conaffinity="0",
                              **pose(visual.find("origin")))
        for i, collision in enumerate(link.findall("collision")):
            mesh = collision.find("geometry/mesh").get("filename")
            stem = f"{name}_collision_{i}"
            shutil.copyfile(source / mesh.removeprefix(AGX_PACKAGE), meshes / f"{stem}.stl")
            ET.SubElement(assets, "mesh", name=stem, file=f"meshes/{stem}.stl")
            is_jaw = name in {"gripper_link1", "gripper_link2"}
            ET.SubElement(body, "geom", name=stem, type="mesh", mesh=stem,
                          rgba="0 0 0 0", group="3", contype="2", conaffinity="3",
                          friction="1.15 .012 .001" if is_jaw else ".65 .005 .0001",
                          condim="4" if is_jaw else "3", **pose(collision.find("origin")))
        if name == "gripper_base":
            # Midpoint between the parallel jaw tips, offset along the tool approach axis.
            ET.SubElement(body, "body", name="gripper_tcp", pos="0 0 .128")
        for child in joints[name]:
            child_name = child.find("child").get("link")
            # The ROS command joint is an empty virtual link. Drive the first physical jaw
            # and enforce the signed relation between the two opposite stock slide axes.
            if child_name != "gripper_link":
                add_link(body, child_name, child)

    add_link(world, "base_link", joints["world"][0])
    # MuJoCo's parent contact filter treats the bolted base as part of the world.
    # The adjacent official base and turret meshes share the joint's occupied volume.
    ET.SubElement(contacts, "exclude", body1="base_link", body2="link1")
    ET.SubElement(equality, "joint", joint1="gripper_joint2", joint2="gripper_joint1",
                  polycoef="0 -1 0 0 0", solref=".004 1")
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(destination / "piper_x.xml", encoding="utf-8", xml_declaration=True)


def archive_model(directory, path):
    with path.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for file in sorted(directory.rglob("*")):
                if file.is_file():
                    info = tarfile.TarInfo(file.relative_to(directory).as_posix())
                    info.size = file.stat().st_size
                    info.mode = 0o644
                    with file.open("rb") as payload:
                        archive.addfile(info, payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="checkout of agilexrobotics/agx_arm_urdf")
    parser.add_argument("destination", type=Path, help="RRL_ROOT/third_party/agilex_piper_x")
    parser.add_argument("--archive", type=Path, help="optional portable gzip archive of the generated files")
    options = parser.parse_args()
    prepare(options.source, options.destination)
    if options.archive:
        archive_model(options.destination, options.archive)
