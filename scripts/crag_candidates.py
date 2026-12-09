"""Possible locations of guidebook crags that have no shape yet, from terrain + guidebook rules.

THESE ARE CANDIDATES, NOT CRAGS. Nothing here enters the inventory (data/geo/) or the parcel
counts. A candidate becomes a crag shape only after someone confirms it (satellite / field / Aris)
and it is added through a normal source.

In:  data/raw/dem/cop30_*.tif                 Copernicus DEM GLO-30 tiles (30 m; free licence)
     data/interim/guidebook_2025/crags.csv    walking time, wall direction (exposure), parking
     data/interim/guidebook_2025/crosswalk.csv + data/geo/crags.geojson   which crags have a shape
     data/geo/parking.geojson                 guidebook parking (walk origin)
     data/raw/osm/osm_cliffs_<date>.json       unnamed OSM cliff lines (supporting evidence only)
Out: data/interim/dem/crag_candidates.geojson  up to TOP_N terrain patches per crag, ranked
     data/interim/dem/validation.csv           the same rules run on crags we already have
     data/interim/dem/README.md

Rules (all from the guidebook, nothing from other climbing sites):
  1. steep:   slope >= SLOPE_MIN on the 30 m terrain model
  2. facing:  downhill direction within +-FACING_TOL of a direction the guidebook prints
  3. reach:   straight-line distance from the walk origin <= walk minutes x M_PER_MIN
              (clamped to REACH_MIN..REACH_MAX m). Origin = the crag's guidebook parking;
              Telendos crags (all reached by boat from Myrties): the Telendos coastline,
              since the water taxi lands next to the crag (most are 1.5-2 km from any OSM pier);
              Pserimos: its port ("walk from Pserimos port")
  4. same island: only land cells on the crag's own island (islands = land areas of the DEM)
  5. not already a crag: cells within 15 m of an existing crag shape are removed
Connected cells form a patch; its cells with slope >= CORE_SLOPE are added as a second feature
("steepest part"), where the wall most likely is. Patches are ranked: an unnamed OSM cliff line inside first,
then size. The TOP_N best are kept.

Usage: python scripts/crag_candidates.py   (after build_layers.py; needs the DEM tiles, see README)
"""
from __future__ import annotations

import csv
import datetime as dt
import json

import numpy as np
import rasterio
import shapely
from rasterio.features import geometry_mask, shapes
from rasterio.merge import merge
from rasterio.warp import Resampling, calculate_default_transform, reproject
from shapely import STRtree
from shapely.geometry import LineString, Point, mapping, shape
from shapely.ops import unary_union

from common import GEO, INTERIM, METRIC_EPSG, RAW, round_coords, write_fc
from osm_extract import to_ll, to_m

TODAY = dt.date.today().isoformat()
OUT = INTERIM / "dem"
SLOPE_MIN, FACING_TOL = 30, 90
M_PER_MIN, REACH_MIN, REACH_MAX = 70, 300, 2500
TOP_N, CELL = 5, 30
CORE_SLOPE = 40  # drawn inside each candidate: where the wall most likely is
BOUNDS = (26.85, 36.88, 27.20, 37.12)  # lon/lat: Kalymnos, Telendos, Pserimos
DIRS = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}
# Boat crags: walk starts at the landing, not at the Kalymnos departure point.
PSERIMOS_PORT = (27.133308, 36.9318211, "Pserimos port: end of OSM ferry route way/938382632 (Kalymnos-Pserimos)")
ISLAND_REF = {"Telendos": (26.912, 36.995), "Pserimos": (27.13, 36.935)}  # a point on each island (lon, lat)
NO_ORIGIN = {"A07": "boat from Palionisos; the book gives no landing point"}


def terrain():
    src = [rasterio.open(p) for p in sorted((RAW / "dem").glob("cop30_*.tif"))]
    if not src:
        raise SystemExit("no DEM tiles in data/raw/dem/: see data/interim/dem/README.md")
    arr, t0 = merge(src, bounds=BOUNDS)
    tr, w, h = calculate_default_transform(src[0].crs, f"EPSG:{METRIC_EPSG}", arr.shape[2], arr.shape[1],
                                           *BOUNDS, resolution=CELL)
    dem = np.full((h, w), np.nan, "float32")
    reproject(arr[0], dem, src_transform=t0, src_crs=src[0].crs, dst_transform=tr,
              dst_crs=f"EPSG:{METRIC_EPSG}", resampling=Resampling.bilinear)
    dem[dem <= 0.5] = np.nan  # sea
    gy, gx = np.gradient(dem, CELL, CELL)  # rows run south
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    aspect = (np.degrees(np.arctan2(-gx, gy)) + 360) % 360  # downhill bearing from north
    xs, ys = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
    X, Y = tr * (xs, ys)
    land = ~np.isnan(dem)
    isl = [shape(g) for g, _ in shapes(land.astype("uint8"), mask=land, transform=tr, connectivity=8)]
    return slope, aspect, X, Y, tr, (h, w), isl


def main():
    slope, aspect, X, Y, tr, hw, isl = terrain()

    def cells(g):
        return ~geometry_mask([mapping(g)], hw, tr, all_touched=True)

    gb = list(csv.DictReader(open(INTERIM / "guidebook_2025/crags.csv", encoding="utf-8")))
    xw = list(csv.DictReader(open(INTERIM / "guidebook_2025/crosswalk.csv", encoding="utf-8")))
    crag_m = {f["properties"]["crag_id"]: to_m(shape(f["geometry"]))
              for f in json.loads((GEO / "crags.geojson").read_text())["features"]}
    park = {f["properties"]["parking_id"]: to_m(shape(f["geometry"]))
            for f in json.loads((GEO / "parking.geojson").read_text())["features"]}
    raw_cliffs = sorted((RAW / "osm").glob("osm_cliffs_*.json"))[-1]
    cl = [(f"way/{e['id']}", to_m(LineString([(q["lon"], q["lat"]) for q in e["geometry"] if q])))
          for e in json.loads(raw_cliffs.read_text())["elements"]
          if e["type"] == "way" and e.get("tags", {}).get("natural") == "cliff"
          and "name" not in e["tags"] and e.get("geometry")]
    ctree = STRtree([g for _, g in cl])

    def island(pt):
        return min(isl, key=lambda g: g.distance(pt))

    def origin(c):
        """-> (origin geometry, its island polygon, description)."""
        if c["island"] == "Pserimos":
            lon, lat, why = PSERIMOS_PORT
            o = to_m(Point(lon, lat))
            return o, island(o), why
        if c["island"] == "Telendos":  # all reached by boat; app crags print only the walk
            g = island(to_m(Point(*ISLAND_REF["Telendos"])))
            return g.exterior, g, "Telendos coastline (boat landing next to the crag; no landing point printed)"
        pid = c["parking_ids"].split(";")[0]
        return park[pid], island(park[pid]), f"guidebook parking {pid}"

    def patches(c, exclude):
        P, home, why = origin(c)
        reach = min(max(float(c["walk_min_high"] or 0) * M_PER_MIN, REACH_MIN), REACH_MAX)
        want = [DIRS[d.strip()] for d in c["exposure"].split(",") if d.strip() in DIRS]
        z = (slope >= SLOPE_MIN) & cells(home)
        idx = np.nonzero(z)
        d = shapely.distance(shapely.points(X[idx], Y[idx]), P)
        keep = np.zeros_like(z)
        keep[idx[0][d <= reach], idx[1][d <= reach]] = True
        z &= keep
        if want:
            off = np.min([np.abs((aspect - a + 180) % 360 - 180) for a in want], axis=0)
            z &= off <= FACING_TOL
        if exclude is not None and not exclude.is_empty:
            z &= ~cells(exclude)
        out = []
        for geom, _ in shapes(z.astype("uint8"), mask=z, transform=tr, connectivity=8):
            g = shape(geom)
            m = cells(g) & z
            a = np.radians(aspect[m])
            face = (np.degrees(np.arctan2(np.sin(a).mean(), np.cos(a).mean())) + 360) % 360
            refs = [cl[i][0] for i in ctree.query(g.buffer(20), predicate="intersects")]
            cm = m & (slope >= CORE_SLOPE)
            core = unary_union([shape(cg) for cg, _ in shapes(cm.astype("uint8"), mask=cm, transform=tr)]) if cm.any() else None
            out.append(dict(g=g, n=int(m.sum()), smax=float(np.nanmax(slope[m])), smean=float(np.nanmean(slope[m])), core=core,
                            face=face, cliffs=refs, dist=g.distance(P)))
        out.sort(key=lambda p: (bool(p["cliffs"]), p["n"]), reverse=True)
        return out, reach, why

    shaped = {r["gb_id"]: [] for r in xw}
    for r in xw:
        if r["source"] == "osm" and r["gb_id"] and r["source_key"] in crag_m:
            shaped[r["gb_id"]].append((r["source_key"], r["level"]))
    all_crags = unary_union([g.buffer(15) for g in crag_m.values()])

    # 1) validation: run the same rules on crags that already have a crag-level shape
    val = []
    for c in gb:
        own = [k for k, lvl in shaped.get(c["gb_id"], []) if lvl == "crag"]
        if not own or c["gb_id"] in NO_ORIGIN:
            continue
        g_own = unary_union([crag_m[k] for k in own])
        others = unary_union([g.buffer(15) for k, g in crag_m.items() if k not in own and g.distance(g_own) > 15])
        ps, _, _ = patches(c, others)
        rank = next((i + 1 for i, p in enumerate(ps) if p["g"].intersects(g_own.buffer(15))), "")
        by_size = sorted(ps, key=lambda p: p["n"], reverse=True)
        rank_size = next((i + 1 for i, p in enumerate(by_size) if p["g"].intersects(g_own.buffer(15))), "")
        val.append(dict(gb_id=c["gb_id"], name=c["name"], patches=len(ps), rank=rank, rank_by_size_only=rank_size))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "validation.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(val[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(val)

    # 2) candidates for crags without any shape
    by_patch = {}
    skipped = []
    for c in gb:
        if shaped.get(c["gb_id"]):
            continue
        if c["gb_id"] in NO_ORIGIN:
            skipped.append(f"{c['gb_id']} {c['name']}: {NO_ORIGIN[c['gb_id']]}")
            continue
        ps, reach, why = patches(c, all_crags)
        if not ps:
            skipped.append(f"{c['gb_id']} {c['name']}: no steep ground facing {c['exposure']} within reach "
                           f"(wall too small for 30 m cells?)")
        for i, p in enumerate(ps[:TOP_N]):
            key = p["g"].wkb
            e = by_patch.setdefault(key, dict(p, crags=[]))
            e["crags"].append(dict(gb_id=c["gb_id"], name=c["name"], rank=i + 1, of=min(len(ps), TOP_N),
                                   exposure=c["exposure"], walk=c["approach_text"], reach=round(reach), origin=why))
    names = {v: k for k, v in DIRS.items()}
    feats = []
    for p in by_patch.values():
        best = min(p["crags"], key=lambda x: x["rank"])
        facing = names[round(p["face"] / 45) % 8 * 45]
        feats.append({
            "type": "Feature",
            "geometry": round_coords(mapping(to_ll(p["g"]))),
            "properties": {
                "candidate_id": "cand_" + "_".join(f"{x['gb_id']}-{x['rank']}" for x in p["crags"]),
                "status": "CANDIDATE: not confirmed, not part of the inventory",
                "candidate_for": "; ".join(f"{x['gb_id']} {x['name']} (#{x['rank']} of {x['of']})" for x in p["crags"]),
                "best_rank": best["rank"],
                "book_facing": best["exposure"], "terrain_facing": facing,
                "book_walk": best["walk"], "walk_origin": best["origin"],
                "dist_from_origin_m": round(p["dist"]), "reach_m": best["reach"],
                "area_ha": round(p["n"] * CELL * CELL / 1e4, 2),
                "max_slope_deg": round(p["smax"]), "mean_slope_deg": round(p["smean"]),
                "osm_unnamed_cliff": "; ".join(p["cliffs"]),
                "geom_method": f"30 m terrain cells: slope >= {SLOPE_MIN} deg, facing within {FACING_TOL} deg "
                               f"of the book's direction, within reach of the walk origin (inferred, not surveyed)",
                "source": "copernicus_dem_30m + guidebook_2025 rules",
                "date_mapped": TODAY,
                "part": f"candidate area (slope >= {SLOPE_MIN} deg)",
            },
        })
        if p["core"] is not None:
            feats.append({"type": "Feature", "geometry": round_coords(mapping(to_ll(p["core"]))),
                          "properties": dict(feats[-1]["properties"], part=f"steepest part (slope >= {CORE_SLOPE} deg)",
                                             area_ha=round(p["core"].area / 1e4, 2))})
    feats.sort(key=lambda f: (f["properties"]["best_rank"], f["properties"]["candidate_id"], f["properties"]["part"]))
    write_fc(OUT / "crag_candidates.geojson", feats)

    n = len(val)
    hit = lambda col, k: sum(1 for v in val if v[col] != "" and v[col] <= k)
    crags_with = len({x["gb_id"] for p in by_patch.values() for x in p["crags"]})
    summary = (f"validation on {n} crags we already have: real crag ranked #1 in {hit('rank', 1)}, top 3 in "
               f"{hit('rank', 3)}, top {TOP_N} in {hit('rank', TOP_N)}, found at all in {hit('rank', 999)}; "
               f"ranked by size only (no OSM-cliff bonus): top {TOP_N} in {hit('rank_by_size_only', TOP_N)}")
    (OUT / "README.md").write_text(f"""# Terrain candidates for crags without a shape (derived; do not edit)

Made by `scripts/crag_candidates.py` on {TODAY}. **Candidates only**: possible locations, to be
confirmed on imagery, in the field or by Aris. They are not part of the inventory (`data/geo/`).

- Terrain: Copernicus DEM GLO-30 (© DLR / Airbus, provided under COPERNICUS by the European Union
  and ESA; free licence), tiles in `data/raw/dem/` (git-ignored), downloaded from
  `https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_<N36|N37>_00_<E026|E027>_00_DEM/`.
- Rules: slope >= {SLOPE_MIN} deg; facing within {FACING_TOL} deg of the guidebook direction; within walk
  minutes x {M_PER_MIN} m (min {REACH_MIN}, max {REACH_MAX} m) of the guidebook parking (Telendos: of
  its coastline, as the water taxi lands next to the crag; Pserimos: of its port); on the crag's own
  island; not within 15 m of an existing crag shape. Patches are ranked
  with an unnamed OSM cliff line first, then size; the top {TOP_N} per crag are kept.
- {len(by_patch)} candidate patches for {crags_with} crags. No candidates: {'; '.join(skipped) or 'none'}.
- {summary}.
  Only unnamed OSM cliffs count for the bonus, so the crags' own named cliffs do not help them here.
  Per-crag results in `validation.csv`.
- Limits: 30 m cells show where steep ground is, not the wall itself; small walls (under ~30 m
  high) and sea-level cliffs can be missed; reach is a straight line, not the walked path.
""")
    print(f"{len(by_patch)} candidate patches for {crags_with} crags; none for: {skipped}")
    print(summary)


if __name__ == "__main__":
    main()
