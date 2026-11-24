import hashlib
import json

import pytest
import yaml

pytest.importorskip("mujoco")

from PIL import Image

from rrl.assets.check import inspect
from rrl.assets.library import AssetLibrary


LIBRARY = AssetLibrary()
KEYS = [f"med_{i:02d}" for i in range(1, 13)] + ["shelf", "basket", "room"]


@pytest.mark.parametrize("key", KEYS)
def test_dimensions_mass_and_drop(key):
    result = inspect(key, LIBRARY)
    assert result["passed"], result
    folder = LIBRARY.root / key
    saved = json.loads((folder / "check.json").read_bytes())
    assert saved["passed"] and saved["metadata_sha256"] == result["metadata_sha256"]
    with Image.open(folder / "thumbnail.png") as picture:
        assert picture.size == (384, 272) and max(hi - lo for lo, hi in picture.getextrema()) > 32


def test_license_and_package_variants():
    stock = [LIBRARY.meta(key) for key in KEYS[:12]]
    assert all(.03 <= m["mass_kg"] <= .12 and m["license"] == "CC0-1.0" for m in stock)
    assert len({m["sha256"]["print.png"] for m in stock}) == 12
    assert all(stock[0][k] == stock[1][k] for k in ("brand", "product", "dimensions_m"))
    assert stock[0]["pack"] != stock[1]["pack"]
    source = LIBRARY.root.parent / "third_party" / "terrazzo_tiles"
    assert "CC0" in (source / "LICENSE").read_text(encoding="utf-8")
    for name, info in yaml.safe_load((source / "source.yaml").read_bytes())["source_files"].items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == info["sha256"]
