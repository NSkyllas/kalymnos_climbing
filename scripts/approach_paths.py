"""Step 3: draft approach paths, from the best available parking spot to each crag.

In:  OSM network (latest data/raw/osm/osm_kalymnos_*.json), data/interim/osm/crags.geojson,
     parking from every source in data/interim/<source>/parking.geojson,
     data/interim/guidebook_2025/{crags,crosswalk}.csv
Out: data/interim/osm/paths.geojson  (geometry follows the OSM network, so source = "osm")

Start point for each crag, best first (`start_method`):
  guidebook_parking    the guidebook's point for that crag (its `serves` list)
  nearest_parking      otherwise the parking spot closest along the network, chosen among the
                       guidebook spots and the OSM car parks more than PARKING_DEDUP_M from any
                       guidebook spot (an OSM car park next to a guidebook spot is the same
                       place, and the guidebook point wins). `parking_source` says which.
Route: shortest walk on OSM roads + trails, roads cost 3x so trails are preferred.

Every path records what it rests on, so nothing looks more certain than it is:
  start_gap_m / end_gap_m  straight-line gap between parking/crag and the network (not walked)
  book_walk_min            the guidebook's walking time, implied_kmh = length / book time
  check                    reasons to doubt the path (empty = no obvious problem)
These are drafts to be replaced by walked GPS tracks.
"""
from __future__ import annotations

import csv
import datetime as dt
import json

import networkx as nx
from shapely import STRtree
from shapely.geometry import LineString, Point, mapping, shape
from shapely.ops import nearest_points

from common import INTERIM, PARKING_DEDUP_M, RAW, SOURCE_RANK, read_fc, round_coords, write_fc
from osm_extract import ROAD_COST, build_graph, to_ll, to_m

TODAY = dt.date.today().isoformat()
SNAP_M = 150           # max gap between a parking spot / crag and the network
GAP_FLAG_M = 50        # gaps above this are flagged
MAX_APPROACH_M = 6000
SPEED_OK_KMH = (1.5, 5.0)  # plausible average approach speed on Kalymnos terrain


def load_parking():
    """-> list of (rank, source, parking_id, metric point, serves set), best rank first.

    Same de-duplication as build_layers.merge_parking: a point within PARKING_DEDUP_M of a
    better-ranked one is dropped, so every path starts from a point of the final layer.
    """
    out = []
    for src, rank in SOURCE_RANK.items():
        for f in read_fc(INTERIM / src / "parking.geojson")["features"]:
            p = f["properties"]
            pt = to_m(shape(f["geometry"]))
            if any(pt.distance(q[3]) < PARKING_DEDUP_M for q in out if q[0] < rank):
                continue
            serves = set(filter(None, str(p.get("serves", "")).split(";")))
            out.append((rank, src, p["parking_id"], pt, serves))
    return out


def main():
    raw = sorted((RAW / "osm").glob("osm_kalymnos_*.json"))[-1]
    G = build_graph(json.loads(raw.read_text())["elements"])
    nodes = list(G.nodes)
    tree = STRtree([Point(n) for n in nodes])

    def snap(geom):
        i = tree.query_nearest(geom, max_distance=SNAP_M)
        return nodes[i[0]] if len(i) else None

    crags = {f["properties"]["crag_id"]: f for f in read_fc(INTERIM / "osm/crags.geojson")["features"]}
    crag_m = {k: to_m(shape(f["geometry"])) for k, f in crags.items()}
    gb_of = {r["source_key"]: r["gb_id"] for r in csv.DictReader(open(INTERIM / "guidebook_2025/crosswalk.csv"))
             if r["source"] == "osm" and r["gb_id"]}
    gb = {r["gb_id"]: r for r in csv.DictReader(open(INTERIM / "guidebook_2025/crags.csv"))}

    parking = load_parking()
    pk_node = {pid: snap(pt) for _, _, pid, pt, _ in parking}
    pk_info = {pid: (src, pt) for _, src, pid, pt, _ in parking}

    # fallback: nearest parking spot (guidebook or remaining OSM) along the network
    any_src = {}
    for _, _, pid, _, _ in parking:  # best rank first: a guidebook spot keeps a shared node
        if pk_node[pid] is not None:
            any_src.setdefault(pk_node[pid], pid)
    _, near_paths = nx.multi_source_dijkstra(G, set(any_src), weight="cost", cutoff=MAX_APPROACH_M * ROAD_COST)

    feats, summary = [], {}
    for cid, cg in crag_m.items():
        gid = gb_of.get(cid, "")
        end = snap(cg)
        gb_pk = [pid for _, src, pid, _, serves in parking if src == "guidebook_2025" and gid in serves]
        if gb_pk:
            pid, method = gb_pk[0], "guidebook_parking"
            start = pk_node[pid]
            route = None
            if start is not None and end is not None:
                try:
                    route = nx.shortest_path(G, start, end, weight="cost")
                except nx.NetworkXNoPath:
                    route = None
        else:
            method = "nearest_parking"
            route = near_paths.get(end) if end is not None else None
            pid = any_src[route[0]] if route else None
        if not route:
            summary[cid] = f"no route ({method})"
            continue

        p_src, p_pt = pk_info[pid]
        crag_pt = nearest_points(cg, Point(route[-1]))[0]
        line = [(p_pt.x, p_pt.y), *route, (crag_pt.x, crag_pt.y)]
        line = [q for i, q in enumerate(line) if i == 0 or q != line[i - 1]]
        ls = LineString(line)
        edges = list(zip(route, route[1:]))
        foot_m = sum(G[a][b]["length"] for a, b in edges if G[a][b]["foot"])
        road_m = sum(G[a][b]["length"] for a, b in edges if not G[a][b]["foot"])
        start_gap = p_pt.distance(Point(route[0]))
        end_gap = crag_pt.distance(Point(route[-1]))

        checks = []
        if start_gap > GAP_FLAG_M:
            checks.append(f"parking {start_gap:.0f} m off network")
        if end_gap > GAP_FLAG_M:
            checks.append(f"crag {end_gap:.0f} m off network")
        if ls.length > MAX_APPROACH_M:
            checks.append("longer than 6 km")
        book, implied = "", ""
        g = gb.get(gid)
        if g and g["walk_min_low"]:
            lo, hi = float(g["walk_min_low"]), float(g["walk_min_high"])
            book = f"{lo:.0f}" if lo == hi else f"{lo:.0f}-{hi:.0f}"
            mid = (lo + hi) / 2
            if mid > 0:
                implied = round(ls.length / 1000 / (mid / 60), 1)
                if not SPEED_OK_KMH[0] <= implied <= SPEED_OK_KMH[1]:
                    checks.append(f"length vs book time: {implied} km/h")
        if method == "nearest_parking":
            checks.append(f"start = nearest {p_src} parking; the guidebook gives none for this crag")

        summary[cid] = "ok" if not checks else "check"
        feats.append({
            "type": "Feature",
            "geometry": round_coords(mapping(to_ll(ls))),
            "properties": {
                "path_id": f"{pid}__{cid}", "from_parking": pid, "parking_source": p_src,
                "start_method": method, "to_crag": cid, "gb_id": gid,
                "length_m": round(ls.length), "footpath_m": round(foot_m), "road_m": round(road_m),
                "start_gap_m": round(start_gap), "end_gap_m": round(end_gap),
                "book_walk_min": book, "implied_kmh": implied,
                "check": "; ".join(checks), "network_source": "osm",
                "source": "osm", "date_mapped": TODAY,
            },
        })

    write_fc(INTERIM / "osm/paths.geojson", feats)
    by = lambda m: sum(1 for f in feats if f["properties"]["start_method"] == m)
    print(f"paths: {len(feats)} ({by('guidebook_parking')} from guidebook parking, "
          f"{by('nearest_parking')} from the nearest parking spot); "
          f"without flags: {sum(1 for f in feats if not f['properties']['check'])}; "
          f"no route: {sum(1 for v in summary.values() if v.startswith('no route'))}")


if __name__ == "__main__":
    main()
