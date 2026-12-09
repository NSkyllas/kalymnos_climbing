"""Step 2: merge every source into the final layers, highest priority first.

Each source lives in data/interim/<source>/{crags,parking,paths}.geojson, where <source>
is a key of SOURCE_RANK (guidebook_2025 = 1 wins over everything; osm = 5 is last).

  crags    per crag_id: geometry from the best-ranked source that has one; each
           attribute from the best-ranked source where it is non-empty.
  paths    per crag: all paths from the best-ranked source that has any for that crag.
  parking  all sources, but a point within PARKING_DEDUP_M (40 m) of a better-ranked point is
           dropped, and only points that serve a crag are kept: `serves` (crags the source
           itself links, e.g. the guidebook) or `draft_path_to` (crags whose draft approach
           path starts there). OSM car parks with neither stay in data/interim/osm/ only.

Out: data/geo/{crags,parking,paths}.geojson, data/geo/coverage.csv (one row per sector,
Bolt Beta list + any extra crag found), and copies in notebooks/public/ for the notebooks
(plus sources.json: source metadata and colours from common.SOURCES).
"""
from __future__ import annotations

import csv
import shutil

from pyproj import Transformer
from shapely.geometry import shape

import json

from common import (GEO, INTERIM, LAYERS, PARKING_DEDUP_M, PUBLIC, REFERENCE, SOURCE_RANK, SOURCES,
                    METRIC_EPSG, read_fc, slug, write_fc)

FWD = Transformer.from_crs(4326, METRIC_EPSG, always_xy=True).transform


def load(layer):
    """-> list of (rank, source, feature), best rank first."""
    out = []
    for src, rank in SOURCE_RANK.items():
        for f in read_fc(INTERIM / src / f"{layer}.geojson")["features"]:
            f["properties"]["source"] = src
            f["properties"]["source_rank"] = rank
            out.append((rank, src, f))
    return sorted(out, key=lambda x: x[0])


def merge_crags():
    by_id = {}
    for rank, src, f in load("crags"):
        by_id.setdefault(f["properties"]["crag_id"], []).append(f)
    merged = []
    for cid, feats in sorted(by_id.items()):
        geom_f = next((f for f in feats if f.get("geometry")), None)
        if geom_f is None:
            continue
        props = {}
        for f in feats:  # best first: only fill what is still empty
            for k, v in f["properties"].items():
                if props.get(k) in (None, "") and v not in (None, ""):
                    props[k] = v
        props["geometry_source"] = geom_f["properties"]["source"]
        props["source"] = feats[0]["properties"]["source"]
        props["sources_all"] = ", ".join(dict.fromkeys(f["properties"]["source"] for f in feats))
        merged.append({"type": "Feature", "geometry": geom_f["geometry"], "properties": props})
    return merged


def merge_paths():
    best = {}
    for rank, src, f in load("paths"):
        crag = f["properties"]["to_crag"]
        if crag not in best or best[crag][0] == rank:
            best.setdefault(crag, (rank, []))[1].append(f)
    return [f for _, fs in sorted(best.values(), key=lambda x: x[0]) for f in fs]


def merge_parking(paths):
    starts = {}
    for p in paths:
        starts.setdefault(p["properties"]["from_parking"], []).append(p["properties"]["to_crag"])
    kept, kept_m = [], []
    for rank, src, f in load("parking"):
        x, y = FWD(*f["geometry"]["coordinates"])
        if any((x - a) ** 2 + (y - b) ** 2 < PARKING_DEDUP_M**2 for a, b in kept_m):
            continue
        kept_m.append((x, y))  # still blocks worse-ranked duplicates even if not kept below
        p = f["properties"]
        p["draft_path_to"] = ";".join(sorted(starts.get(p["parking_id"], [])))
        if p.get("serves") or p["draft_path_to"]:
            kept.append(f)
    missing = set(starts) - {f["properties"]["parking_id"] for f in kept}
    assert not missing, f"paths start from parking that is not in the merged layer: {missing}"
    return kept


def coverage(crags, paths):
    with open(REFERENCE / "sectors_boltbeta.csv") as fh:
        bb = [r["sector_name"] for r in csv.DictReader(fh)]
    have = {f["properties"]["crag_id"]: f["properties"] for f in crags}
    pathed = {f["properties"]["to_crag"] for f in paths}
    rows = []
    for name in bb:
        cid = slug(name)
        p = have.get(cid, {})
        rows.append(dict(crag_id=cid, name=p.get("name", name), in_boltbeta=True,
                         has_geometry=cid in have, geometry_source=p.get("geometry_source", ""),
                         geom_method=p.get("geom_method", ""), island=p.get("island", ""),
                         has_path=cid in pathed))
    for cid, p in sorted(have.items()):
        if cid not in {slug(n) for n in bb}:
            rows.append(dict(crag_id=cid, name=p["name"], in_boltbeta=False, has_geometry=True,
                             geometry_source=p["geometry_source"], geom_method=p.get("geom_method", ""),
                             island=p.get("island", ""), has_path=cid in pathed))
    with open(GEO / "coverage.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


def publish():
    """Copy what the notebooks read into notebooks/public/."""
    dst = PUBLIC / "data"
    dst.mkdir(parents=True, exist_ok=True)
    for layer in LAYERS:
        shutil.copy(GEO / f"{layer}.geojson", dst / f"{layer}.geojson")
    shutil.copy(GEO / "coverage.csv", dst / "coverage.csv")
    (dst / "sources.json").write_text(json.dumps(SOURCES, ensure_ascii=False, indent=1))
    for src in [*SOURCE_RANK, "ktimatologio", "dem"]:  # ranked sources + context layers (dem: crag candidates)
        for p in [*(INTERIM / src).glob("*.geojson"), *(INTERIM / src).glob("*.csv")]:
            (dst / src).mkdir(exist_ok=True)
            shutil.copy(p, dst / src / p.name)


def main():
    crags, paths = merge_crags(), merge_paths()
    parking = merge_parking(paths)
    write_fc(GEO / "crags.geojson", crags)
    write_fc(GEO / "parking.geojson", parking)
    write_fc(GEO / "paths.geojson", paths)
    rows = coverage(crags, paths)
    publish()
    bb = [r for r in rows if r["in_boltbeta"]]
    print(f"crags {len(crags)} | parking {len(parking)} | paths {len(paths)} | "
          f"Bolt Beta sectors with geometry {sum(r['has_geometry'] for r in bb)}/{len(bb)}, "
          f"with path {sum(r['has_path'] for r in bb)}/{len(bb)}")


if __name__ == "__main__":
    main()
