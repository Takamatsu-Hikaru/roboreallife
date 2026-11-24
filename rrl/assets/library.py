"""Copy MJCF assets into scenes, sharing materials and meshes across instances."""

from copy import deepcopy
from functools import lru_cache
import os
from pathlib import Path
from xml.etree import ElementTree as ET

import yaml


class AssetLibrary:
    def __init__(self, root=None):
        self.root = Path(root or Path(__file__).resolve().parents[2] / "assets" / "pharmacy")

    def meta(self, asset_id):
        return yaml.safe_load((self.root / asset_id / "meta.yaml").read_bytes())

    @lru_cache(maxsize=32)
    def _model(self, asset_id):
        return ET.parse(self.root / asset_id / "model.xml")

    def place(self, mjcf, asset_id, instance, pos=(0, 0, 0), *, dynamic=False, yaw=0, file_base=None, quat=None):
        """Place a model. yaw is in degrees regardless of the destination compiler setting; quat (wxyz)
        overrides yaw for tilted placements, e.g. a bottle standing on a sloped lane."""
        from math import cos, radians, sin

        model = self._model(asset_id)
        assets = mjcf.find("asset")
        if assets is None:
            assets = ET.SubElement(mjcf, "asset")
        existing = {(a.tag, a.get("name")) for a in assets}
        for source in model.getroot().findall("asset/*"):
            if (source.tag, source.get("name")) in existing:
                continue
            element = deepcopy(source)
            if "file" in element.attrib:
                path = (self.root / asset_id / element.get("file")).resolve()
                element.set("file", Path(os.path.relpath(path, file_base)).as_posix() if file_base else str(path))
            assets.append(element)
        world = mjcf.find("worldbody")
        if world is None:
            world = ET.SubElement(mjcf, "worldbody")
        body = deepcopy(model.find("worldbody/body"))
        half = radians(yaw) / 2
        orientation = " ".join(map(str, quat)) if quat is not None else f"{cos(half)} 0 0 {sin(half)}"
        body.attrib.update(name=instance, pos=" ".join(map(str, pos)), quat=orientation)
        for geom in body.findall("geom"):
            geom.set("name", f"{instance}_{geom.get('name')}")
        if dynamic:
            body.insert(0, ET.Element("freejoint", name=f"{instance}_free"))
        world.append(body)
        return body
