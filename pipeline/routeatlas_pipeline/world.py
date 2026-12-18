"""Country shapes for the globe: Natural Earth 1:50m via the world-atlas package, slimmed to land + names."""
from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

WORLD_ATLAS = "https://registry.npmjs.org/world-atlas/-/world-atlas-2.0.2.tgz"


def slim_world(topo: dict) -> dict:
    countries = topo["objects"]["countries"]
    return {
        "type": "Topology",
        "transform": topo.get("transform"),
        "arcs": topo["arcs"],
        "objects": {
            "land": topo["objects"]["land"],
            "countries": {"type": countries["type"], "geometries": [
                {k: v for k, v in g.items() if k in ("type", "arcs")} | {"properties": {"name": g.get("properties", {}).get("name", "")}}
                for g in countries["geometries"]]},
        },
    }


def build_world(http, out_path) -> int:
    blob = http.get_bytes(WORLD_ATLAS)
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        topo = json.load(tf.extractfile("package/countries-50m.json"))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(slim_world(topo), separators=(",", ":")), encoding="utf-8")
    return out.stat().st_size
