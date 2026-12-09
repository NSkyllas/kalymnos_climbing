"""Step 2: parse the hand-transcribed guidebook Crag Planner and link other sources to it.

In:  data/interim/guidebook_2025/planner_raw.csv  (transcribed as printed, book pp. 4-15 + crag index;
     scans in data/raw/guidebook_2025/scans/, never committed)
     data/reference/sectors_boltbeta.csv, data/interim/osm/crags.geojson,
     data/reference/guidebook_aliases.csv (manual name -> guidebook name)
Out: data/interim/guidebook_2025/crags.csv      one row per guidebook crag, parsed fields
     data/interim/guidebook_2025/crosswalk.csv  every Bolt Beta sector / OSM crag -> gb_id

The guidebook is the source of truth (rank 1). Its crag numbers (01-61, A01-A38) become the
crag key; Bolt Beta and OSM names are matched onto them, either to the crag itself or to one of
its sub-sectors. Summary text from the book is deliberately not transcribed (copyright).
"""
from __future__ import annotations

import csv
import json
import re

from common import INTERIM, REFERENCE, norm, slug, write_fc

GB = INTERIM / "guidebook_2025"
MONTHS = {m: i for i, m in enumerate(
    "january february march april may june july august september october november december".split(), 1)}


def parse_walk(t: str):
    t0 = t.lower()
    m = re.search(r"(\d+)(?: to (\d+))?-minute walk", t0)
    lo = int(m.group(1)) if m else (0 if "no walking" in t0 else None)
    hi = int(m.group(2)) if m and m.group(2) else lo
    boat = "boat" in t0
    extras = [x for x in ("via ferrata", "fixed rope", "roadside") if x in t0]
    return lo, hi, boat, "; ".join(extras)


def parse_shade(t: str):
    t0 = t.lower()
    until = re.search(r"until (\d\d:\d\d)", t0)
    after = re.search(r"after (\d\d:\d\d)", t0)
    return (until.group(1) if until else "", after.group(1) if after else "",
            "all day" in t0, "at parts" in t0 or "varies" in t0)


SEASON_WORDS = {"spring": (3, 5), "autumn": (9, 11)}


def _span(a: int, b: int) -> list[int]:
    return list(range(a, b + 1)) if a <= b else list(range(a, 13)) + list(range(1, b + 1))


def parse_season(t: str) -> str:
    """-> months as '11,12,1,2,3,4'. 'Spring'=Mar-May, 'Autumn'=Sep-Nov (our reading, not the book's)."""
    t0 = t.lower().strip()
    if "year" in t0:
        return ",".join(map(str, range(1, 13)))
    m = re.fullmatch(r"(\w+) to (\w+)", t0)
    if m and m.group(1) in MONTHS and m.group(2) in MONTHS:
        return ",".join(map(str, _span(MONTHS[m.group(1)], MONTHS[m.group(2)])))
    if m and m.group(1) in SEASON_WORDS and m.group(2) in SEASON_WORDS:  # "Spring to Autumn"
        return ",".join(map(str, _span(SEASON_WORDS[m.group(1)][0], SEASON_WORDS[m.group(2)][1])))
    months = []
    for w in re.split(r",| and ", t0):  # "Autumn and Spring", "Spring, Autumn"
        a, b = SEASON_WORDS[w.strip()]
        months += _span(a, b)
    return ",".join(map(str, sorted(months)))


def island(group: str) -> str:
    return {"Kalymnos": "Kalymnos", "Telendos": "Telendos", "App only (Kaly)": "Kalymnos",
            "App only (Telend)": "Telendos", "App only (Other)": "Pserimos"}[group]


def build_crags():
    rows = list(csv.DictReader(open(GB / "planner_raw.csv", encoding="utf-8")))
    out = []
    for r in rows:
        lo, hi, boat, extra = parse_walk(r["approach"])
        s_until, s_after, s_all, s_part = parse_shade(r["shade"])
        grades = [int(r[k]) for k in ("r_upto_5c", "r_6a_6b", "r_6c_7a", "r_7b_up")]
        out.append({
            "gb_id": r["gb_id"], "crag_id": slug(r["name"]), "name": r["name"],
            "island": island(r["group"]), "in_book": not r["group"].startswith("App only"),
            "gb_page": r["gb_page"], "gb_page_check": r["page_check"],
            "sub_sectors": r["sub_sectors"],
            "approach_text": r["approach"], "walk_min_low": lo, "walk_min_high": hi,
            "boat": boat, "approach_extra": extra,
            "routes_upto_5c": grades[0], "routes_6a_6b": grades[1], "routes_6c_7a": grades[2],
            "routes_7b_up": grades[3], "routes_total": sum(grades),
            "exposure": r["exposure"], "shade_text": r["shade"], "shade_until": s_until,
            "shade_after": s_after, "shade_all_day": s_all, "shade_partial": s_part,
            "season_text": r["season"], "season_months": parse_season(r["season"]),
            "busy": int(r["busy"]), "source": "guidebook_2025",
        })
    return out


def name_index(crags):
    """norm(name) -> (gb_id, gb crag name, level, matched sub-sector)."""
    idx = {}
    for c in crags:
        idx[norm(c["name"])] = (c["gb_id"], c["name"], "crag", "")
        for sub in filter(None, (s.strip() for s in c["sub_sectors"].split(";"))):
            for key in (sub, f"{c['name']} {sub}"):  # "Balcony" and "Skalia Balcony"
                idx.setdefault(norm(key), (c["gb_id"], c["name"], "sub_sector", sub))
    aliases = REFERENCE / "guidebook_aliases.csv"
    if aliases.exists():
        by_name = {norm(c["name"]): c for c in crags}
        for a in csv.DictReader(open(aliases, encoding="utf-8")):
            c = by_name[norm(a["gb_name"])]
            idx[norm(a["alias"])] = (c["gb_id"], c["name"], a["level"], a.get("sub_sector", ""))
    return idx


def crosswalk(crags):
    idx = name_index(crags)
    rows = []
    for r in csv.DictReader(open(REFERENCE / "sectors_boltbeta.csv", encoding="utf-8")):
        hit = idx.get(norm(r["sector_name"]))
        rows.append(dict(source="boltbeta", source_name=r["sector_name"], source_key=slug(r["sector_name"]),
                         gb_id=hit[0] if hit else "", gb_name=hit[1] if hit else "",
                         level=hit[2] if hit else "unmatched", sub_sector=hit[3] if hit else ""))
    osm = json.loads((INTERIM / "osm/crags.geojson").read_text())["features"]
    for f in osm:
        p = f["properties"]
        names = [p["name"], *[n.strip() for n in p["osm_names"].split(";")]]
        hit = next((idx[norm(n)] for n in names if norm(n) in idx), None)
        rows.append(dict(source="osm", source_name=p["name"], source_key=p["crag_id"],
                         gb_id=hit[0] if hit else "", gb_name=hit[1] if hit else "",
                         level=hit[2] if hit else "unmatched", sub_sector=hit[3] if hit else ""))
    return rows


def build_parking(crags, merge_m: float = 10.0):
    """Crag-page 'GPS' points -> parking points (they sit on roads, 0.4-1.6 km from the crags).

    Points within `merge_m` of each other become one parking spot serving several crags
    (e.g. 05 The Beach and 06 Secret Garden print the same coordinates).
    """
    from math import cos, radians, hypot

    names = {c["gb_id"]: c["name"] for c in crags}
    spots = []
    for r in csv.DictReader(open(GB / "gps_raw.csv", encoding="utf-8")):
        lat, lon = float(r["lat"]), float(r["lon"])
        for s in spots:
            dx = (lon - s["lon"]) * 111320 * cos(radians(lat))
            dy = (lat - s["lat"]) * 110540
            if hypot(dx, dy) <= merge_m:
                s["serves"].append(r["gb_id"])
                break
        else:
            spots.append({"lat": lat, "lon": lon, "serves": [r["gb_id"]]})
    feats = []
    for s in spots:
        feats.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]},
            "properties": {
                "parking_id": "gb_p" + "_".join(s["serves"]),
                "name": " / ".join(names[g] for g in s["serves"]),
                "serves": ";".join(s["serves"]),
                "kind": "approach start (crag page GPS)",
                "source": "guidebook_2025",
                "date_mapped": "2026-12-09",
            },
        })
    write_fc(GB / "parking.geojson", feats)
    return feats


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    crags = build_crags()
    # sanity checks on the transcription
    ids = [c["gb_id"] for c in crags]
    assert len(ids) == len(set(ids)) == 99, len(ids)
    pages = [int(c["gb_page"]) for c in crags if c["gb_page"]]
    assert pages == sorted(pages), "book page numbers should increase with crag number"
    assert all(c["walk_min_low"] is not None or c["boat"] for c in crags)
    write(GB / "crags.csv", crags)
    xw = crosswalk(crags)
    write(GB / "crosswalk.csv", xw)
    parking = build_parking(crags)
    print(f"guidebook parking: {len(parking)} spots serving "
          f"{sum(len(f['properties']['serves'].split(';')) for f in parking)} crags")
    for src in ("boltbeta", "osm"):
        rs = [r for r in xw if r["source"] == src]
        um = [r["source_name"] for r in rs if r["level"] == "unmatched"]
        print(f"{src}: {len(rs) - len(um)}/{len(rs)} linked to a guidebook crag; unmatched: {um}")
    linked = {r["gb_id"] for r in xw if r["gb_id"]}
    print(f"guidebook crags with no Bolt Beta/OSM link: "
          f"{[c['gb_id'] + ' ' + c['name'] for c in crags if c['gb_id'] not in linked]}")


if __name__ == "__main__":
    main()
