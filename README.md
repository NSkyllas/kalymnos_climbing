# Kalymnos climbing map

Volunteer mapping project for [Rebolt Kalymnos](https://reboltkalymnos.org/)
(Kalymnos Climbing Association). Agreed with Dimitris and Aris in October 2026.

**Goal:** one map of the whole island (Kalymnos and probably Telendos) with

| Layer | Geometry | File |
|---|---|---|
| Crags / sectors | Polygon | `data/geo/crags.geojson` |
| Parking spots | Point | `data/geo/parking.geojson` |
| Approach paths (parking → crag) | LineString | `data/geo/paths.geojson` |

## Layout

```
data/
  geo/          # the three map layers, GeoJSON, WGS84 (EPSG:4326)
  reference/    # non-spatial lookups, e.g. the sector list from Bolt Beta
  raw/          # GPX tracks, field notes, downloads (git-ignored)
docs/
  schema.md     # attribute fields for each layer
scripts/        # validation and map-building scripts
```

## Decisions (2026-12-09)

- **Deliverable:** an interactive web map (Leaflet or MapLibre) that can be embedded on
  reboltkalymnos.org.
- **Scope:** Kalymnos and Telendos.
- **Editing:** QGIS, editing `data/geo/*.geojson` directly.
- **Geometry sources:** (1) OpenStreetMap, as the starting point for crags, parking and
  footpaths (`scripts/fetch_osm.py`); (2) traces drawn on satellite imagery; (3) the
  Rebolt / Climb Kalymnos guidebook data, if Aris and Katie agree. OSM-derived data
  is ODbL, so the map must credit OSM and any data we share back stays ODbL.

## Data sources so far

- **Sector names:** 123 sectors listed on <https://boltbeta.org/kalymnos>
  (retrieved 2026-12-09) → `data/reference/sectors_boltbeta.csv`. Bolt Beta has no
  coordinates, so every geometry has to come from elsewhere.
- Geometry sources still to be decided (see open questions in `docs/schema.md`).

## Conventions

- One feature per crag, keyed by `crag_id` (lowercase slug, e.g. `grande_grotta`).
  Parking and paths reference crags through that id.
- Coordinates in WGS84 lon/lat, at most 6 decimals (~0.1 m).
- Every feature records its `source` and `date_mapped`.
