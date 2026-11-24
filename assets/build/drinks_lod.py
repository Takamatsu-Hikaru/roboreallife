"""Low-detail stand-ins of the drinks v1 family for set dressing (bottles nobody touches).

The full bottles have about 16,700 faces each (PET shell, liquid, ridged cap, label); a store wall of
about a thousand of them makes every CPU-rasterised frame take seconds. A stand-in keeps the same
label mesh and texture, liquid and cap colours and outline, with a 16-sided opaque body (about 500
faces). Only static instances use it; every bottle a task can touch keeps the full model.

    python assets/build/drinks_lod.py      # writes assets/drinks_lod/<id>/
"""

import shutil
from xml.etree import ElementTree as ET


import yaml

from common import ASSETS, Asset

FULL = ASSETS / "drinks"
LOD = ASSETS / "drinks_lod"
H = .1025          # half height; origin at the geometric centre like the full model
# (radius, z) outline: body, shoulder, neck, under the cap
# The full model's label wraps at r = 31.1 mm over z = -48.5..31.5 mm; the body is recessed to
# 30.6 mm across that band so the label is not buried.
BODY = [(0, -H), (.0300, -H), (.0325, -H + .008), (.0325, -.052), (.0306, -.050), (.0306, .033), (.0320, .036),
        (.0285, .055), (.0170, .074), (.0135, .082), (.0135, .086), (0, .086)]
CAP = [(0, .086), (.0150, .086), (.0150, H), (0, H)]


def rgba(model, tag):
    node = model.find(f"asset/material[@name='{model.getroot().get('model')}_{tag}']")
    values = [float(v) for v in node.get("rgba").split()]
    return values[:3], float(node.get("roughness", .5))


def stand_in(key):
    model = ET.parse(FULL / key / "model.xml")
    meta = yaml.safe_load((FULL / key / "meta.yaml").read_bytes())
    a = Asset(key, meta["dimensions_m"], meta["mass_kg"], meta["friction"],
              f"{key} 的低模替身（布景用，不可交互）：外形、标签网格与贴图、液体和瓶盖颜色同原模型。", library=LOD,
              full_model=f"assets/drinks/{key}",
              brand=meta.get("brand"), product=meta.get("product"), pack=meta.get("pack"))
    liquid, rough = rgba(model, "liquid")
    cap, cap_rough = rgba(model, "cap")
    a.material("body", liquid, rough=rough)
    a.material("cap", cap, rough=cap_rough)
    shutil.copy(FULL / key / "label.png", a.folder / "label.png")
    a.material("label", (1, 1, 1), rough=.53, texture="label.png")
    a.mesh["body"].lathe(BODY, n=16)
    a.mesh["cap"].lathe(CAP, n=12)
    read_obj(FULL / key / "label.obj", a.mesh["label"])    # same mesh, so the label UVs still fit
    a.collision("body", (0, 0, 0), (.065, .065, 2 * H), 1, "cylinder", condim=4)
    a.save()


def read_obj(path, mesh):
    """Load an OBJ written by common.Mesh (shared v/vt indices) into a Mesh."""
    for line in path.read_text(encoding="ascii").splitlines():
        kind, *rest = line.split()
        if kind == "v":
            mesh.vertices.append(tuple(float(v) for v in rest))
        elif kind == "vt":
            mesh.uvs.append(tuple(float(v) for v in rest))
        elif kind == "f":
            pairs = [p.split("/") for p in rest]
            if any(v != t for v, t in pairs):
                raise ValueError(f"{path}: vertex and texture indices differ")
            mesh.faces.append(tuple(int(v) for v, _ in pairs))


if __name__ == "__main__":
    LOD.mkdir(parents=True, exist_ok=True)
    for folder in sorted(FULL.glob("drink_v1_*")):
        stand_in(folder.name)
