# Kalymnos climbing map

Volunteer mapping project for [Rebolt Kalymnos](https://reboltkalymnos.org/)
(Kalymnos Climbing Association). Agreed with Dimitris and Aris in October 2026.

**Purpose:** an inventory of every crag, approach path and parking spot on Kalymnos and
Telendos, to support an official request (by the Kalymnos club and/or the Hellenic Mountaineering
& Climbing Federation, EOOA) to the Municipality of Kalymnos and/or the Greek ministry to make them
**protected areas**. Precision and transparency come first; this is not a consumer app. See `CLAUDE.md`.

**Deliverable:** one map of the whole island (Kalymnos and probably Telendos) with

| Layer | Geometry | File |
|---|---|---|
| Crags / sectors | Polygon | `data/geo/crags.geojson` |
| Parking spots | Point | `data/geo/parking.geojson` |
| Approach paths (parking → crag) | LineString | `data/geo/paths.geojson` |

Plus a review-only layer, **not** part of the inventory: possible locations of guidebook crags that
have no shape yet (`data/interim/dem/crag_candidates.geojson`, terrain + guidebook rules).

**Status (2026-12-09):** parking for 99/99 guidebook crags; crag shapes for 64/99 (OSM: climbing
features plus named cliffs/caves matching a guidebook name); 74 draft paths; terrain candidates for
33 of the 35 crags without a shape (A07 Kardama and A38 Pserimos have none).

## Layout

```
data/
  geo/          # final merged layers, GeoJSON, WGS84 (EPSG:4326) + coverage.csv
  interim/      # one folder per source (guidebook_2025, field_gps, satellite_trace, osm) + context (ktimatologio)
                #   + dem/ (crag candidates from the terrain model; review only)
  reference/    # non-spatial lookups, e.g. the sector list from Bolt Beta
  raw/          # GPX tracks, field notes, downloads: osm/, dem/ (Copernicus tiles), ... (git-ignored)
docs/
  schema.md     # attribute fields for each layer
  sources.md    # source ranking (guidebook first) and merge rules
scripts/        # pipeline steps
notebooks/      # map.py: the one marimo notebook (map + checklist), exported to site/
```

## Decisions (2026-12-09)

- **Deliverable:** an interactive web map (Leaflet or MapLibre) that can be embedded on
  reboltkalymnos.org.
- **Scope:** Kalymnos and Telendos.
- **Editing:** QGIS. Edit the per-source layers in `data/interim/<source>/`, never
  `data/geo/`, which `build_layers.py` regenerates.
- **Crag shapes:** keep the OSM buffer method (cliff line + 12 m) for now; more area downhill of
  the wall later. theCrag: cross-check by eye only (its API terms forbid storing its data).
- **Geometry sources**, in priority order: the guidebook (2025), then our own GPS
  tracks, then satellite tracing, with OpenStreetMap as the automatic first draft. OSM-derived data
  is ODbL, so the map must credit OSM and any data we share back stays ODbL.
- **Sharing:** one marimo notebook, `notebooks/map.py`, with a single map (parking, paths, crags,
  touched cadastre parcels, plus unconfirmed crag candidates as a separate layer) and a per-crag checklist, exported as a static in-browser page
  (`scripts/export_site.sh`).

## Source of truth

Aris' **Kalymnos Climbing Guidebook (revised 2025)** always has priority over every other
source. See `docs/sources.md` for the full ranking and how the merge applies it.

## Pipeline

| Step | Script | Output |
|---|---|---|
| 0. download OSM | `scripts/fetch_osm.py` | `data/raw/osm/` |
| 1. OSM → draft layers | `scripts/osm_extract.py` | `data/interim/osm/` |
| 2. guidebook planner + parking (book GPS, app coordinates, inferred links) | `scripts/guidebook_planner.py` | `data/interim/guidebook_2025/{crags,crosswalk}.csv`, `parking.geojson` |
| 3. draft approach paths (guidebook parking first) | `scripts/approach_paths.py` | `data/interim/osm/paths.geojson` |
| merge all sources by priority | `scripts/build_layers.py` | `data/geo/` + `notebooks/public/` |
| 4. **possible** locations of crags without a shape (terrain 30 m + guidebook rules; candidates only, not inventory) | `scripts/crag_candidates.py` | `data/interim/dem/` (needs `data/raw/dem/`, see its README) |
| 5. cadastre parcels under crags/paths/parking | `scripts/ktimatologio_parcels.py` | `data/interim/ktimatologio/` |
| review | `notebooks/map.py` (one map + checklist) | `site/` via `scripts/export_site.sh` |

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once
.venv/bin/python scripts/fetch_osm.py        # optional: refresh OSM
.venv/bin/python scripts/osm_extract.py
.venv/bin/python scripts/guidebook_planner.py
.venv/bin/python scripts/approach_paths.py
.venv/bin/python scripts/build_layers.py
.venv/bin/python scripts/crag_candidates.py       # step 4; needs data/raw/dem/ (not in git)
.venv/bin/python scripts/ktimatologio_parcels.py   # step 5; run after build_layers (also republishes step 4)   # needs data/raw/ktimatologio/ (not in git)
.venv/bin/marimo edit notebooks/map.py            # explore / edit locally
scripts/export_site.sh                            # static site in site/, runs in the browser
python -m http.server --directory site            # preview, then host site/ anywhere static
```

The exported pages run fully in the browser (WebAssembly), with no server, so the `site/`
folder can go on GitHub Pages or the Rebolt website to share with Aris and Dimitris.

## Data sources so far

- **Sector names:** 123 sectors listed on <https://boltbeta.org/kalymnos>
  (retrieved 2026-12-09) → `data/reference/sectors_boltbeta.csv`. Bolt Beta has no
  coordinates, so every geometry has to come from elsewhere.
- **OpenStreetMap** (2026-12-09): 57/123 sectors have a crag shape, 45 have a path. Draft only.
- **Guidebook 2025:** printed copy only. Crag index + Crag Planner (pp. 4–15) were hand-transcribed
  to `data/interim/guidebook_2025/planner_raw.csv` (99 crags, no descriptions). Photos of the pages
  are in `data/raw/guidebook_2025/scans/` (git-ignored, never published). The overview map photo
  is deliberately **not** used for locations. Each crag page prints a `GPS` point = parking /
  approach start; transcribed for crags **01–61** (32 typed in by hand from the book, no photo) in
  `data/interim/guidebook_2025/gps_raw.csv`. All Telendos crags (51–61) print one point on Kalymnos
  at Myrties, probably the boat to Telendos.
- **Guidebook app (Approach tab):** screenshots of the app-only crags A01–A38 (A28 Cross typed in by hand, no screenshot).
  Parking coordinates in the access text were transcribed to
  `data/interim/guidebook_2025/app_access_raw.csv` (32 points for A01–A31; the Telendos and Pserimos app
  crags are reached by boat and give none). The app text itself is not copied.
- Guidebook parking total (book + app, identical points merged): 53 spots serving all 99 crags.
  Inferred, and labelled as such: the 6 Telendos app crags share the Myrties point; A38 Pserimos
  starts at the Pothia ferry terminal (located from OSM).
  Every point lies within 32 m of an OSM road or path.
- **Hellenic Cadastre (Ktimatologio):** South Aegean parcel shapefile, extract 2026-12-04, kept as the
  original zip in `data/raw/ktimatologio/` (git-ignored) and read in place. Used as background
  and to list which parcels (KAEK) each crag, path and parking touches. Reuse terms not yet checked.
  The cadastre's open orthophoto WMS works in QGIS but not in browsers, so it is not a notebook basemap.
- **Basemaps:** Esri satellite (default), OpenStreetMap, OpenTopoMap (contours, CC-BY-SA).
- Checked and documented in `docs/data_sources.md`: OpenClimbing (= OSM, nothing new), Wikiloc,
  theCrag, BMC RAD (blocked automated access; check by hand; reference only).

## Conventions

- One feature per crag, keyed by `crag_id` (lowercase slug, e.g. `grande_grotta`).
  Parking and paths reference crags through that id.
- Coordinates in WGS84 lon/lat, at most 6 decimals (~0.1 m).
- Every feature records its `source` and `date_mapped`.
