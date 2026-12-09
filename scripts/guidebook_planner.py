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


# Roles in app_access_raw.csv that become parking / approach-start points. `waypoint` (a
# turn-off on the way) and `none` (the app prints no coordinate) stay in the raw file only.
APP_KIND = {
    "parking": "parking (app)",
    "parking_alt": "alternative parking (app)",
    "approach_start": "approach start (app)",
    "boat_departure": "boat departure (app)",
}


def build_parking(crags, merge_m: float = 10.0):
    """Guidebook coordinates -> parking / approach-start points.

    Two as-printed inputs, both rank 1 (guidebook_2025):
      gps_raw.csv         the `GPS` line on each book crag page (crags 01-61)
      app_access_raw.csv  coordinates in the app's Approach text (app-only crags A01-A38)
    Points within `merge_m` of each other become one spot serving several crags, across both
    inputs (e.g. 02 Kastri in the book and A02 Sophie in the app print the same point).
    """
    from math import cos, radians, hypot

    names = {c["gb_id"]: c["name"] for c in crags}
    rows = [dict(r, kind="approach start (crag page GPS)", printed_in="book")
            for r in csv.DictReader(open(GB / "gps_raw.csv", encoding="utf-8"))]
    rows += [dict(r, kind=APP_KIND[r["role"]], printed_in="app")
             for r in csv.DictReader(open(GB / "app_access_raw.csv", encoding="utf-8"))
             if r["role"] in APP_KIND]
    spots = []
    for r in rows:
        lat, lon = float(r["lat"]), float(r["lon"])
        for s in spots:
            dx = (lon - s["lon"]) * 111320 * cos(radians(lat))
            dy = (lat - s["lat"]) * 110540
            if hypot(dx, dy) <= merge_m:
                break
        else:
            s = {"lat": lat, "lon": lon, "rows": []}
            spots.append(s)
        s["rows"].append(r)

    def uniq(xs):
        return list(dict.fromkeys(x for x in xs if x))

    # Hand-made links (data/reference/guidebook_parking_inferred.csv) for crags with no printed
    # coordinate: either join the spot of another crag (`same_start_as`), or a point located from
    # another source (`lat`/`lon` + `point_source`, e.g. the Pothia ferry terminal for Pserimos).
    # Kept apart in `serves_inferred`, never as printed.
    for r in csv.DictReader(open(REFERENCE / "guidebook_parking_inferred.csv", encoding="utf-8")):
        if r["same_start_as"]:
            s = next(s for s in spots if any(x["gb_id"] == r["same_start_as"] for x in s["rows"]))
            kind = f"inferred: same start as {r['same_start_as']}"
        else:
            s = {"lat": float(r["lat"]), "lon": float(r["lon"]), "rows": [], "located_by": r["point_source"]}
            spots.append(s)
            kind = "inferred: boat departure"
        s["rows"].append(dict(gb_id=r["gb_id"], kind=kind, printed_in="", notes=r["reason"], inferred=True))

    feats, ids = [], set()
    for s in spots:
        serves = uniq(r["gb_id"] for r in s["rows"])
        notes = uniq(r["notes"] for r in s["rows"] if not r["notes"].startswith("identical to"))
        printed = uniq(r["gb_id"] for r in s["rows"] if not r.get("inferred"))
        inferred = [g for g in serves if g not in printed]
        # id from printed crags only, so it stays stable; a wholly inferred spot says so
        pid = "gb_p" + "_".join(printed) if printed else "gb_p" + "_".join(serves) + "_inferred"
        if all(r.get("role") == "parking_alt" for r in s["rows"]):
            pid += "_alt"  # e.g. A23 Pythari: second, alternative approach
        assert pid not in ids, f"duplicate parking_id {pid}"
        ids.add(pid)
        feats.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]},
            "properties": {
                "parking_id": pid,
                "name": " / ".join(names[g] for g in serves),
                "serves": ";".join(serves),
                "serves_inferred": ";".join(inferred),
                "kind": "; ".join(uniq(r["kind"] for r in s["rows"])),
                "printed_in": "; ".join(uniq(r["printed_in"] for r in s["rows"])),
                "geom_method": (f"inferred location, not printed in the guidebook: {s['located_by']}"
                                if s.get("located_by") else "coordinate transcribed as printed (not surveyed)"),
                "source": "guidebook_2025",
                "date_mapped": "2026-12-09",
                "notes": "; ".join(uniq(notes + ([f"{', '.join(inferred)}: no coordinate printed; linked here by "
                                                  "inference (data/reference/guidebook_parking_inferred.csv)"]
                                                 if inferred else []))),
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
    parking = build_parking(crags)
    for c in crags:  # which guidebook parking spot(s) serve each crag; empty = none printed / transcribed yet
        c["parking_ids"] = ";".join(f["properties"]["parking_id"] for f in parking
                                    if c["gb_id"] in f["properties"]["serves"].split(";"))
        c["parking_inferred"] = any(c["gb_id"] in f["properties"]["serves_inferred"].split(";") for f in parking)
    write(GB / "crags.csv", crags)
    xw = crosswalk(crags)
    write(GB / "crosswalk.csv", xw)
    served = {g for f in parking for g in f["properties"]["serves"].split(";")}
    print(f"guidebook parking: {len(parking)} spots serving {len(served)}/{len(crags)} crags")
    print("guidebook crags WITHOUT parking: "
          f"{[c['gb_id'] + ' ' + c['name'] + (' (boat)' if c['boat'] else '') for c in crags if not c['parking_ids']]}")
    for src in ("boltbeta", "osm"):
        rs = [r for r in xw if r["source"] == src]
        um = [r["source_name"] for r in rs if r["level"] == "unmatched"]
        print(f"{src}: {len(rs) - len(um)}/{len(rs)} linked to a guidebook crag; unmatched: {um}")
    linked = {r["gb_id"] for r in xw if r["gb_id"]}
    print(f"guidebook crags with no Bolt Beta/OSM link: "
          f"{[c['gb_id'] + ' ' + c['name'] for c in crags if c['gb_id'] not in linked]}")


if __name__ == "__main__":
    main()
