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

# Everything shown on the maps, with one fixed colour per source (used in the notebook
# via notebooks/public/data/sources.json). `kind`: data that becomes features, a
# names-only reference, or a basemap.
SOURCES = {
    "guidebook_2025": dict(
        rank=1, kind="data", colour="#ff006e", label="Guidebook 2025 (Aris Theodoropoulos)",
        provides="Crag names, sector layout, parking, approaches, walking times: source of truth",
        licence="© A. Theodoropoulos / Climb Kalymnos; publication only with written permission",
        url="https://aristheodoropoulos.com/gr/", status="printed copy; Crag Planner (pp. 4-15) + crag index transcribed; parking for all 99 crags: book GPS 01-61, app coordinates A01-A31, inferred A32-A38 (2026-12-09)"),
    "field_gps": dict(
        rank=2, kind="data", colour="#fb5607", label="Own GPS tracks",
        provides="Walked approach tracks and parking waypoints",
        licence="own data", url="", status="not started"),
    "satellite_trace": dict(
        rank=3, kind="data", colour="#ffbe0b", label="Satellite tracing (QGIS)",
        provides="Crag outlines and paths drawn on imagery",
        licence="own data (traced on Esri imagery)", url="", status="not started"),
    "boltbeta": dict(
        rank=4, kind="reference", colour="#8338ec", label="Bolt Beta",
        provides="123 sector names and route counts (no coordinates); used for the checklist",
        licence="© Bolt Beta / Rebolt Kalymnos", url="https://boltbeta.org/kalymnos",
        status="retrieved 2026-12-09"),
    "osm": dict(
        rank=5, kind="data", colour="#3a86ff", label="OpenStreetMap",
        provides="Automatic draft: crags, route start points, parking, trail and road network",
        licence="ODbL 1.0, © OpenStreetMap contributors", url="https://www.openstreetmap.org/copyright",
        status="downloaded 2026-12-09"),
    "esri_imagery": dict(
        rank=None, kind="basemap", colour="#888888", label="Esri World Imagery",
        provides="Satellite basemap (background only)",
        licence="© Esri, Maxar, Earthstar Geographics",
        url="https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9", status="live tiles"),
    "ktimatologio": dict(
        rank=None, kind="context", colour="#fefae0", label="Hellenic Cadastre parcels (Ktimatologio)",
        provides="Land parcels with their KAEK code: which parcels each crag, path and parking touches",
        licence="© Hellenic Cadastre (Ktimatologio); reuse terms to check",
        url="https://www.ktimatologio.gr", status="parcel extract 2026-12-04 (South Aegean shapefile)"),
    "dem": dict(
        rank=None, kind="candidates", colour="#c77dff", label="Terrain candidates (Copernicus DEM 30 m + guidebook rules)",
        provides="Possible locations of guidebook crags that have no shape yet: steep ground facing the book's "
                 "direction, within walking reach. Candidates only, not part of the inventory",
        licence="Copernicus DEM GLO-30 © DLR e.V. 2010-2014 and © Airbus 2014-2018, provided under COPERNICUS "
                "by the European Union and ESA; all rights reserved (free licence)",
        url="https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model",
        status="scripts/crag_candidates.py, 2026-12-09"),
    "opentopomap": dict(
        rank=None, kind="basemap", colour="#888888", label="OpenTopoMap",
        provides="Topographic basemap: contours, hillshade, cliffs (from OSM + SRTM elevation)",
        licence="© OpenStreetMap contributors, SRTM | map style © OpenTopoMap (CC-BY-SA)",
        url="https://opentopomap.org/about", status="live tiles"),
    "osm_tiles": dict(
        rank=None, kind="basemap", colour="#888888", label="OpenStreetMap tiles",
        provides="Street-map basemap (background only)",
        licence="© OpenStreetMap contributors", url="https://www.openstreetmap.org/copyright",
        status="live tiles"),
}
assert all(SOURCES[k]["rank"] == r for k, r in SOURCE_RANK.items())

# UTM 35N: metric CRS for buffering / distances on Kalymnos (~27 E).
METRIC_EPSG = 32635

# A parking point within this distance of a better-ranked one is the same spot: the
# better-ranked point is kept (guidebook first). Used by approach_paths and build_layers.
PARKING_DEDUP_M = 40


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
