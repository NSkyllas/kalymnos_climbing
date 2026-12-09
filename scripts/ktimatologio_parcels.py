"""Step 4: Hellenic Cadastre (Ktimatologio) parcels under the crags, paths and parking.

In:  data/raw/ktimatologio/periferia_notiou_egaiou.zip  (original download, read in place; contains
     Periferia_Notiou_Egaiou_20261204.shp: South Aegean parcels, EPSG:2100, fields KAEK + extract date; git-ignored)
     data/raw/ktimatologio/kalymnos_aoi_epsg2100.json (area of interest drawn on maps.ktimatologio.gr)
     data/geo/{crags,paths,parking}.geojson (merged layers from build_layers.py)
Out: data/interim/ktimatologio/parcels_near_features.geojson  parcels within NEAR_M of any feature (WGS84)
     data/interim/ktimatologio/overlaps.csv  every feature x parcel it touches, measured in EPSG:2100

All measuring is done in the Greek Grid (EPSG:2100), the cadastre's own CRS. Overlaps are only as
good as our draft geometry (most crag shapes are still approximate buffers; see geom_method).
KAEK codes containing 'ΕΚ' are the cadastre's special properties (ειδικά ακίνητα).
"""
from __future__ import annotations

import csv
import json

import shapely
from pyogrio.raw import read
from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import mapping, shape
from shapely.ops import transform

from common import GEO, INTERIM, RAW, round_coords, write_fc

SRC = f"/vsizip/{RAW / 'ktimatologio/periferia_notiou_egaiou.zip'}/Periferia_Notiou_Egaiou_20261204.shp"
AOI = RAW / "ktimatologio/kalymnos_aoi_epsg2100.json"
OUT = INTERIM / "ktimatologio"
NEAR_M = 200          # parcels kept for the map: within this distance of any crag / path / parking
SIMPLIFY_M = 0.5      # web copy only; overlaps are measured on the original geometry
TO_2100 = Transformer.from_crs(4326, 2100, always_xy=True).transform
TO_4326 = Transformer.from_crs(2100, 4326, always_xy=True).transform


def load_parcels():
    rings = json.loads(AOI.read_text())["features"][0]["geometry"]["rings"]
    aoi = shapely.Polygon(rings[0])
    meta, _, wkb, fields = read(SRC, bbox=aoi.bounds, columns=["KAEK", "bLfSpnVr"])
    geoms = shapely.from_wkb(wkb)
    keep = shapely.intersects(geoms, aoi)
    names = list(meta["fields"])
    kaek = fields[names.index("KAEK")][keep]
    date = fields[names.index("bLfSpnVr")][keep]
    return list(geoms[keep]), list(kaek), list(date)


def load_features():
    out = []
    for layer, key in (("crags", "crag_id"), ("paths", "path_id"), ("parking", "parking_id")):
        for f in json.loads((GEO / f"{layer}.geojson").read_text())["features"]:
            p = f["properties"]
            src = p.get("geometry_source") or p.get("source", "")
            out.append((layer, p[key], p.get("name") or p.get("to_crag", ""), src, transform(TO_2100, shape(f["geometry"]))))
    return out


def main():
    geoms, kaek, date = load_parcels()
    tree = STRtree(geoms)
    feats = load_features()

    rows, near = [], set()
    for layer, fid, name, src, g in feats:
        near.update(tree.query(g.buffer(NEAR_M), predicate="intersects").tolist())
        for i in tree.query(g, predicate="intersects"):
            inter = geoms[i].intersection(g)
            rows.append({
                "feature_type": layer, "feature_id": fid, "name": name, "feature_source": src,
                "kaek": kaek[i], "special_property": "ΕΚ" in kaek[i],
                "overlap_m2": round(inter.area, 1) if layer == "crags" else "",
                "overlap_m": round(inter.length, 1) if layer == "paths" else "",
                "parcel_area_m2": round(geoms[i].area),
                "cadastre_extract": date[i],
            })

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "overlaps.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    touched = {r["kaek"] for r in rows}
    web = []
    for i in sorted(near):
        g = transform(TO_4326, geoms[i].simplify(SIMPLIFY_M, preserve_topology=True))
        web.append({"type": "Feature", "geometry": round_coords(mapping(g)),
                    "properties": {"kaek": kaek[i], "area_m2": round(geoms[i].area),
                                   "special_property": "ΕΚ" in kaek[i], "touched": kaek[i] in touched}})
    write_fc(OUT / "parcels_near_features.geojson", web)
    (OUT / "README.md").write_text(
        "Derived from the Hellenic Cadastre (Ktimatologio) parcel extract of 2026-12-04 for the South Aegean\n"
        "(data/raw/ktimatologio, git-ignored) by scripts/ktimatologio_parcels.py.\n"
        "Terms of reuse of the cadastre data still to be checked (see docs/official_requirements.md).\n"
    )
    by = lambda t: len({r["feature_id"] for r in rows if r["feature_type"] == t})
    print(f"parcels in AOI {len(geoms)}; near features {len(web)}; touched {len(touched)} "
          f"(special ΕΚ: {sum('ΕΚ' in k for k in touched)}); features on parcels: crags {by('crags')}, "
          f"paths {by('paths')}, parking {by('parking')}")

    from build_layers import publish  # copy into notebooks/public/

    publish()


if __name__ == "__main__":
    main()
