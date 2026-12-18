import json

from routeatlas_pipeline.world import slim_world


def test_slim_world_keeps_land_and_country_names_only():
    topo = {"type": "Topology", "transform": {"scale": [1, 1], "translate": [0, 0]},
            "arcs": [[[0, 0], [1, 1]], [[1, 1], [2, 0]]],
            "objects": {
                "countries": {"type": "GeometryCollection", "geometries": [
                    {"type": "Polygon", "arcs": [[0, 1]], "id": "826", "properties": {"name": "United Kingdom", "extra": "x"}}]},
                "land": {"type": "GeometryCollection", "geometries": [{"type": "Polygon", "arcs": [[0, 1]]}]},
                "junk": {"type": "GeometryCollection", "geometries": []}}}
    out = slim_world(topo)
    assert set(out["objects"]) == {"countries", "land"}
    assert out["objects"]["countries"]["geometries"][0]["properties"] == {"name": "United Kingdom"}
    assert out["arcs"] == topo["arcs"] and out["transform"] == topo["transform"]
    text = json.dumps(out)
    assert "extra" not in text and "junk" not in text
