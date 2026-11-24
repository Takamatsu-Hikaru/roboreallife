"""Metre-scale indexed meshes and explicitly separate visual and collision geometry."""

from collections import defaultdict
import hashlib
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml

ASSETS = Path(__file__).resolve().parents[1]
LIBRARY = ASSETS / "pharmacy"


def nums(values):
    return " ".join(f"{v:.7g}" for v in values)


def pitch(deg):
    """Rotation about +Y by deg (positive lowers the +X end): (3x3 matrix, MuJoCo wxyz quat)."""
    a = np.radians(deg)
    matrix = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    return matrix, (np.cos(a/2), 0., np.sin(a/2), 0.)


class Mesh:
    def __init__(self):
        self.vertices = []
        self.uvs = []
        self.faces = []

    def quad(self, points, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
        i = len(self.vertices) + 1
        self.vertices.extend(points)
        self.uvs.extend(uv)
        self.faces.extend([(i, i+1, i+2), (i, i+2, i+3)])

    def tri(self, points, uv=((0, 0), (1, 0), (0, 1))):
        i = len(self.vertices) + 1
        self.vertices.extend(points)
        self.uvs.extend(uv)
        self.faces.append((i, i+1, i+2))

    def box(self, center, size, face_uv=None, rot=None):
        # Outward CCW order. The first quad is the shopper-facing (-X) face, right = -Y.
        # rot: optional 3x3 rotation about the box centre (e.g. pitch(7)[0] for a sloped shelf).
        x, y, z = np.asarray(size) / 2
        corners = [
            [(-x,y,-z), (-x,-y,-z), (-x,-y,z), (-x,y,z)],
            [(x,-y,-z), (x,y,-z), (x,y,z), (x,-y,z)],
            [(-x,-y,-z), (x,-y,-z), (x,-y,z), (-x,-y,z)],
            [(x,y,-z), (-x,y,-z), (-x,y,z), (x,y,z)],
            [(-x,y,z), (-x,-y,z), (x,-y,z), (x,y,z)],
            [(x,y,-z), (x,-y,-z), (-x,-y,-z), (-x,y,-z)],
        ]
        for i, corners_i in enumerate(corners):
            local = np.asarray(corners_i, dtype=float)
            points = (local @ np.asarray(rot).T if rot is not None else local) + center
            self.quad(points, face_uv[i]) if face_uv else self.quad(points)

    def tube(self, start, end, radius, n=12):
        a, b = np.asarray(start), np.asarray(end)
        axis = b - a
        axis /= np.linalg.norm(axis)
        normal = np.array([0., 0., 1.]) if abs(axis[2]) < .9 else np.array([0., 1., 0.])
        u = np.cross(axis, normal)
        u /= np.linalg.norm(u)
        v = np.cross(axis, u)
        ring = [radius*(np.cos(t)*u + np.sin(t)*v) for t in np.arange(n)*2*np.pi/n]
        for i, r in enumerate(ring):
            s = ring[(i+1) % n]
            self.quad((a+r, a+s, b+s, b+r))
        for p, reverse in ((a, True), (b, False)):
            i = len(self.vertices)+1
            self.vertices.extend(p+r for r in ring)
            self.uvs.extend([(0., 0.)]*n)
            for j in range(1, n-1):
                tri = (i, i+j, i+j+1)
                self.faces.append(tri[::-1] if reverse else tri)

    def lathe(self, profile, n=40, u_range=(0., 1.), v_range=None):
        """Revolve (radius, z) points about +Z. U wraps around the axis, V follows the profile."""
        profile = [(float(r), float(z)) for r, z in profile]
        lengths = np.r_[0, np.cumsum([np.hypot(r1-r0, z1-z0) for (r0, z0), (r1, z1) in zip(profile, profile[1:])])]
        v0, v1 = v_range or (0., 1.)
        vs = v0 + (v1-v0) * lengths / max(lengths[-1], 1e-9)
        for k in range(n):
            a0, a1 = 2*np.pi*k/n, 2*np.pi*(k+1)/n
            u0 = u_range[0] + (u_range[1]-u_range[0])*k/n
            u1 = u_range[0] + (u_range[1]-u_range[0])*(k+1)/n
            for (r0, z0), (r1, z1), va, vb in zip(profile, profile[1:], vs, vs[1:]):
                points = [(r0*np.cos(a0), r0*np.sin(a0), z0), (r0*np.cos(a1), r0*np.sin(a1), z0),
                          (r1*np.cos(a1), r1*np.sin(a1), z1), (r1*np.cos(a0), r1*np.sin(a0), z1)]
                self.quad(points, ((u0, va), (u1, va), (u1, vb), (u0, vb)))

    def save(self, path):
        lines = ["v "+nums(v) for v in self.vertices] + ["vt "+nums(uv) for uv in self.uvs]
        for face in self.faces:
            lines.append("f "+" ".join(f"{i}/{i}" for i in face))
        path.write_text("\n".join(lines)+"\n", encoding="ascii")


class Asset:
    def __init__(self, key, dims, mass, friction, basis, *, library=None, **meta):
        self.key = key
        # Each scene family keeps its own library directory; the pharmacy is the default.
        self.folder = Path(library or LIBRARY) / key
        self.folder.mkdir(parents=True, exist_ok=True)
        self.xml = ET.Element("mujoco", model=key)
        self.defs = ET.SubElement(self.xml, "asset")
        self.body = ET.SubElement(ET.SubElement(self.xml, "worldbody"), "body", name=key)
        self.mesh = defaultdict(Mesh)
        self.physical = []
        self.meta = dict(id=key, version="1.0.0", source="RoboRealLife procedural asset",
                         license="CC0-1.0", dimensions_m=list(dims), mass_kg=mass,
                         measurement_basis=basis, friction=list(friction), **meta)

    def material(self, tag, rgb, *, rough=.54, metal=0., texture=None, layers=None, alpha=1, **attr):
        settings = dict(name=f"{self.key}_{tag}", rgba=nums((*rgb, alpha)), roughness=str(rough),
                        metallic=str(metal), **attr)
        maps = dict(layers or {})
        if texture:
            maps = {"rgb": texture, **maps}
        mat = ET.Element("material", settings)
        for role, path in maps.items():
            name = f"{self.key}_{tag}_{role}"
            ET.SubElement(self.defs, "texture", name=name, type="2d", file=path)
            ET.SubElement(mat, "layer", role=role, texture=name)
        self.defs.append(mat)

    def collision(self, name, pos, size, mass_share, shape="box", condim=None, *, quat=None, friction=None,
                  priority=None):
        """size is the full XYZ extent; a cylinder uses size[0] as diameter and size[2] as height.

        quat orients the geom (wxyz). friction + priority give this geom its own contact friction:
        MuJoCo uses the higher-priority geom's friction for a pair (otherwise the larger of the two),
        which is how a low-friction lane surface lets a grippy bottle slide.
        """
        extra = {}
        if quat is not None:
            extra["quat"] = nums(quat)
        if friction is not None:
            extra["friction"] = nums(friction)
        if priority is not None:
            extra["priority"] = str(priority)
        self.physical.append((name, tuple(pos), tuple(size), shape, condim, mass_share, extra))

    def save(self):
        for tag, mesh in self.mesh.items():
            mesh.save(self.folder / f"{tag}.obj")
            label = f"{self.key}_{tag}"
            ET.SubElement(self.defs, "mesh", name=label, file=f"{tag}.obj")
            ET.SubElement(self.body, "geom", name=f"view_{tag}", type="mesh", mesh=label,
                          material=label, contype="0", conaffinity="0", group="2", mass="0")
        total = sum(row[5] for row in self.physical)
        for name, pos, size, shape, condim, share, own in self.physical:
            half = np.asarray(size)/2
            extra = {"condim": str(condim)} if condim else {}
            # Attribute order is part of the asset hash: keep the original order and append new ones.
            own = dict(own)
            friction = own.pop("friction", nums(self.meta["friction"]))
            ET.SubElement(self.body, "geom", name=name, type=shape, pos=nums(pos), **extra,
                          size=nums(half if shape == "box" else (half[0], half[2])),
                          mass=nums([self.meta["mass_kg"]*share/total]), friction=friction,
                          contype="1", conaffinity="1", group="3", rgba="0 0 0 0", **own)
        ET.indent(self.xml, space="  ")
        ET.ElementTree(self.xml).write(self.folder/"model.xml", encoding="utf-8", xml_declaration=True)
        files = {self.folder/"model.xml", *(self.folder/group.get("file") for group in self.defs if "file" in group.attrib)}
        import os
        self.meta["sha256"] = {Path(os.path.relpath(f, self.folder)).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
                               for f in sorted(files)}
        (self.folder/"meta.yaml").write_text(yaml.safe_dump(self.meta, allow_unicode=True, sort_keys=False), encoding="utf-8")
