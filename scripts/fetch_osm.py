"""Download OSM data for Kalymnos + Telendos (Overpass JSON, ODbL).

Output: data/raw/osm/osm_kalymnos_<YYYYMMDD>.json  climbing features, parking, all highways
        data/raw/osm/osm_cliffs_<YYYYMMDD>.json    every natural=cliff and named cave entrance
        (many crags are mapped in OSM only as a named cliff, without climbing tags)
Public Overpass servers are often overloaded, so this tries several with backoff.
Usage: python scripts/fetch_osm.py
"""
import datetime as dt
import json
import pathlib
import time
import urllib.parse
import urllib.request

BBOX = (36.90, 26.88, 37.10, 27.10)  # S, W, N, E: Kalymnos + Telendos
ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
b = ",".join(map(str, BBOX))
QUERY = f"""[out:json][timeout:120];
(
  nwr["sport"="climbing"]({b});
  nwr["climbing"]({b});
  nwr["amenity"="parking"]({b});
  way["highway"]({b});
);
out geom;"""
CLIFF_QUERY = (f'[out:json][timeout:120];(nwr["natural"="cliff"]({b});'
               f'nwr["natural"="cave_entrance"]["name"]({b}););out geom;')

OUT = pathlib.Path(__file__).resolve().parents[1] / "data/raw/osm"


def fetch(query: str = QUERY, prefix: str = "osm_kalymnos", max_rounds: int = 4) -> pathlib.Path:
    OUT.mkdir(parents=True, exist_ok=True)
    body = urllib.parse.urlencode({"data": query}).encode()
    wait = 10
    for rnd in range(max_rounds):
        for ep in ENDPOINTS:
            try:
                req = urllib.request.Request(ep, data=body, headers={"User-Agent": "kalymnos-climbing-map/0.1"})
                with urllib.request.urlopen(req, timeout=180) as r:
                    data = json.loads(r.read())
                path = OUT / f"{prefix}_{dt.date.today():%Y%m%d}.json"
                path.write_text(json.dumps(data))
                print(f"ok: {ep} -> {path} ({len(data['elements'])} elements)")
                return path
            except Exception as e:  # server busy, HTML error page, timeout
                print(f"round {rnd + 1} {ep}: {type(e).__name__}: {e}")
        print(f"all endpoints failed, sleeping {wait}s")
        time.sleep(wait)
        wait *= 2
    raise SystemExit("Overpass unavailable, try again later")


if __name__ == "__main__":
    fetch()
    fetch(CLIFF_QUERY, "osm_cliffs")
