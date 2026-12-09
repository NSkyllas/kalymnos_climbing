"""Step 1: turn the raw OSM download into draft crag / parking / path layers.

In:  data/raw/osm/osm_kalymnos_<date>.json and osm_cliffs_<date>.json (latest of each),
     data/reference/sectors_boltbeta.csv, data/reference/name_aliases.csv,
     data/interim/guidebook_2025/planner_raw.csv + data/reference/guidebook_aliases.csv (names only)
Out: data/interim/osm/{crags,parking}.geojson   (source = "osm", rank 5)
     data/interim/osm/route_nodes.geojson             (route start points, for context)

Everything here is a draft. Higher-priority sources (guidebook first) override it in
build_layers.py.

Crag geometry, best first (`geom_method`):
  outline      closed OSM way drawn around the crag
  line_buffer  open way along the cliff foot, buffered 12 m
  routes_hull  convex hull of the crag's route start points, buffered 12 m
  point_buffer single OSM point, buffered 25 m (location only)
Which OSM features count as a crag:
  - climbing=crag, or a sport=climbing way without a climbing=* tag (as tagged by climbers);
  - a natural=cliff, named natural=cave_entrance or sport=climbing feature without a climbing=* tag,
    ONLY if its name exactly matches a guidebook crag, sub-sector or recorded guidebook alias
    (many crags are mapped only as a named cliff; unrelated cliffs stay out).
Approach paths are built later by approach_paths.py (they need the guidebook parking).
build_graph() here is reused there.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from collections import defaultdict

import networkx as nx  # used by build_graph
from pyproj import Transformer
from shapely.geometry import LineString, MultiPoint, Point, Polygon, mapping
from shapely.ops import transform, unary_union

from common import INTERIM, METRIC_EPSG, RAW, REFERENCE, island_of, norm, round_coords, slug, write_fc

TODAY = dt.date.today().isoformat()
FWD = Transformer.from_crs(4326, METRIC_EPSG, always_xy=True).transform
INV = Transformer.from_crs(METRIC_EPSG, 4326, always_xy=True).transform
METHOD_RANK = {"outline": 0, "line_buffer": 1, "routes_hull": 2, "point_buffer": 3}
FOOT = {"path", "footway", "steps", "track", "bridleway", "pedestrian"}
ROAD_COST = 3.0


def to_m(g):
    return transform(FWD, g)


def to_ll(g):
    return transform(INV, g)


def way_coords(el):
    return [(p["lon"], p["lat"]) for p in el.get("geometry", []) if p]


def load_names():
    sectors = {}
    with open(REFERENCE / "sectors_boltbeta.csv") as f:
        for r in csv.DictReader(f):
            sectors[norm(r["sector_name"])] = r["sector_name"]
    aliases = {}
    with open(REFERENCE / "name_aliases.csv") as f:
        for r in csv.DictReader(f):
            aliases[norm(r["alias"])] = (r["crag_name"], r["confidence"])
    return sectors, aliases


def resolve(osm_name, lon, lat, sectors, aliases):
    """-> (canonical name, matched_by)."""
    k = norm(osm_name)
    if k in sectors:
        return sectors[k], "exact"
    if k in aliases:
        target, conf = aliases[k]
        if target == "Telendos North Face" and island_of(lon, lat) != "Telendos":
            return osm_name, "osm_only"
        return target, f"alias_{conf}"
    return osm_name, "osm_only"


def guidebook_names():
    """Normalised guidebook crag / sub-sector / alias names (as printed; used only to pick OSM features)."""
    names = set()
    for r in csv.DictReader(open(INTERIM / "guidebook_2025/planner_raw.csv", encoding="utf-8")):
        names.add(norm(r["name"]))
        for sub in filter(None, (x.strip() for x in r["sub_sectors"].split(";"))):
            names |= {norm(sub), norm(f"{r['name']} {sub}")}
    for a in csv.DictReader(open(REFERENCE / "guidebook_aliases.csv", encoding="utf-8")):
        names.add(norm(a["alias"]))
    return names


def crag_candidates(elements, nodes_by_id, gb_names=frozenset()):
    """Yield (osm_name, metric geometry, method, osm_ref) for crag-level OSM features."""
    for el in elements:
        t = el.get("tags", {})
        name = t.get("name")
        is_crag = t.get("climbing") == "crag" or (
            t.get("sport") == "climbing" and el["type"] == "way" and "climbing" not in t
        ) or (
            "climbing" not in t and bool(name) and norm(name) in gb_names
            and (t.get("natural") in ("cliff", "cave_entrance") or t.get("sport") == "climbing")
        )
        if not is_crag or not name:
            continue
        ref = f"{el['type']}/{el['id']}"
        if el["type"] == "node":
            yield name, to_m(Point(el["lon"], el["lat"])).buffer(25), "point_buffer", ref
        elif el["type"] == "way":
            c = way_coords(el)
            if len(c) >= 4 and c[0] == c[-1]:
                yield name, to_m(Polygon(c)), "outline", ref
            elif len(c) >= 2:
                yield name, to_m(LineString(c)).buffer(12), "line_buffer", ref
        elif el["type"] == "relation":
            pts, outlines = [], []
            for m in el.get("members", []):
                if m["type"] == "node":
                    n = nodes_by_id.get(m["ref"])
                    if n:
                        pts.append((n["lon"], n["lat"]))
                    elif "lon" in m:
                        pts.append((m["lon"], m["lat"]))
                elif m["type"] == "way" and m.get("geometry"):
                    c = [(p["lon"], p["lat"]) for p in m["geometry"] if p]
                    if len(c) >= 4 and c[0] == c[-1]:
                        outlines.append(Polygon(c))
                    else:
                        pts.extend(c)
            if outlines:
                yield name, to_m(unary_union(outlines)), "outline", ref
            elif len(pts) >= 3:
                yield name, to_m(MultiPoint(pts)).convex_hull.buffer(12), "routes_hull", ref
            elif pts:
                yield name, to_m(MultiPoint(pts)).centroid.buffer(25), "point_buffer", ref


def build_crags(elements, nodes_by_id):
    sectors, aliases = load_names()
    groups = defaultdict(list)
    for osm_name, g, method, ref in crag_candidates(elements, nodes_by_id, guidebook_names()):
        if osm_name.lower() == "kalymnos":
            continue
        c = to_ll(g.centroid)
        name, matched = resolve(osm_name, c.x, c.y, sectors, aliases)
        groups[slug(name)].append(dict(name=name, osm_name=osm_name, g=g, method=method, ref=ref, matched=matched))

    feats, metric = [], {}
    for cid, cands in sorted(groups.items()):
        best = min(METHOD_RANK[c["method"]] for c in cands)
        keep = [c for c in cands if METHOD_RANK[c["method"]] == best]
        g = unary_union([c["g"] for c in keep])
        metric[cid] = g
        ll = to_ll(g)
        cen = ll.centroid
        feats.append({
            "type": "Feature",
            "geometry": round_coords(mapping(ll)),
            "properties": {
                "crag_id": cid,
                "name": keep[0]["name"],
                "osm_names": "; ".join(sorted({c["osm_name"] for c in cands})),
                "matched_by": keep[0]["matched"],
                "in_boltbeta": keep[0]["matched"] != "osm_only",
                "island": island_of(cen.x, cen.y),
                "geom_method": keep[0]["method"],
                "n_osm_features": len(cands),
                "osm_refs": "; ".join(c["ref"] for c in cands),
                "source": "osm",
                "date_mapped": TODAY,
            },
        })
    return feats, metric


def build_parking(elements):
    feats, metric = [], []
    for el in elements:
        t = el.get("tags", {})
        if t.get("amenity") != "parking":
            continue
        if el["type"] == "node":
            p = Point(el["lon"], el["lat"])
        else:
            c = way_coords(el)
            if not c:
                continue
            p = (Polygon(c) if len(c) >= 4 and c[0] == c[-1] else LineString(c)).centroid
        pid = f"osm_{el['type'][0]}{el['id']}"
        feats.append({
            "type": "Feature",
            "geometry": round_coords(mapping(p)),
            "properties": {
                "parking_id": pid,
                "name": t.get("name", ""),
                "access": t.get("access", ""),
                "osm_ref": f"{el['type']}/{el['id']}",
                "source": "osm",
                "date_mapped": TODAY,
            },
        })
        metric.append((pid, to_m(p)))
    return feats, metric


def build_graph(elements):
    G = nx.Graph()
    for el in elements:
        hw = el.get("tags", {}).get("highway")
        if el["type"] != "way" or not hw:
            continue
        factor = 1.0 if hw in FOOT else ROAD_COST
        pts = [FWD(lon, lat) for lon, lat in way_coords(el)]
        for a, b in zip(pts, pts[1:]):
            a, b = (round(a[0], 1), round(a[1], 1)), (round(b[0], 1), round(b[1], 1))
            d = Point(a).distance(Point(b))
            G.add_edge(a, b, length=d, cost=d * factor, foot=hw in FOOT)
    return G


def build_route_nodes(elements):
    feats = []
    for el in elements:
        t = el.get("tags", {})
        if el["type"] == "node" and t.get("climbing") == "route_bottom":
            feats.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [round(el["lon"], 6), round(el["lat"], 6)]},
                "properties": {"name": t.get("name", ""), "grade": t.get("climbing:grade:french", "")},
            })
    return feats


def main():
    raw = sorted((RAW / "osm").glob("osm_kalymnos_*.json"))[-1]
    elements = json.loads(raw.read_text())["elements"]
    cliffs = sorted((RAW / "osm").glob("osm_cliffs_*.json"))
    if cliffs:
        seen = {(e["type"], e["id"]) for e in elements}
        elements += [e for e in json.loads(cliffs[-1].read_text())["elements"] if (e["type"], e["id"]) not in seen]
    nodes_by_id = {e["id"]: e for e in elements if e["type"] == "node"}

    crags, crags_m = build_crags(elements, nodes_by_id)
    parking, parking_m = build_parking(elements)

    out = INTERIM / "osm"
    write_fc(out / "crags.geojson", crags)
    write_fc(out / "parking.geojson", parking)
    write_fc(out / "route_nodes.geojson", build_route_nodes(elements))
    (out / "README.md").write_text(
        f"Derived from {raw.name}{' + ' + cliffs[-1].name if cliffs else ''} by scripts/osm_extract.py on {TODAY}.\n"
        "© OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright).\n"
    )
    print(f"{raw.name}: {len(crags)} crags, {len(parking)} parking (paths: see approach_paths.py)")


if __name__ == "__main__":
    main()
