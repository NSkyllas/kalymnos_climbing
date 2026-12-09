"""Shared paths, source priority and helpers for the Kalymnos map pipeline."""
from __future__ import annotations

import json
import pathlib
import re
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
INTERIM = ROOT / "data/interim"      # one folder per source, same 3 layers each
REFERENCE = ROOT / "data/reference"
GEO = ROOT / "data/geo"              # final merged layers
PUBLIC = ROOT / "notebooks/public"   # copies the notebooks read (and ship with the web export)

LAYERS = ("crags", "parking", "paths")

# Lower rank wins. Aris Theodoropoulos' "Kalymnos Climbing Guidebook (revised 2025)"
# is the source of truth: when it has a value (name, geometry, attribute) it overrides
# everything else. See docs/sources.md.
SOURCE_RANK = {
    "guidebook_2025": 1,   # Aris' guidebook, revised 2025 (source of truth)
    "field_gps": 2,        # our own GPS tracks / points on the island
    "satellite_trace": 3,  # digitised in QGIS on imagery
    "boltbeta": 4,         # names / route counts only, no geometry
    "osm": 5,              # OpenStreetMap (ODbL), automatic draft
}

# UTM 35N: metric CRS for buffering / distances on Kalymnos (~27 E).
METRIC_EPSG = 32635


def norm(name: str) -> str:
    """Loose key for matching names across sources (accents, case, punctuation)."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def slug(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def read_fc(path: pathlib.Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {"type": "FeatureCollection", "features": []}


def write_fc(path: pathlib.Path, features: list[dict], name: str | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fc = {"type": "FeatureCollection", "name": name or path.stem, "features": features}
    path.write_text(json.dumps(fc, ensure_ascii=False, indent=1))


def round_coords(geom: dict, nd: int = 6) -> dict:
    def r(c):
        return [round(c[0], nd), round(c[1], nd)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return {"type": geom["type"], "coordinates": r(geom["coordinates"])}


def island_of(lon: float, lat: float) -> str:
    """Rough split: Telendos sits west of the Masouri/Myrties channel."""
    return "Telendos" if (lon < 26.937 and 36.97 < lat < 37.02) else "Kalymnos"
