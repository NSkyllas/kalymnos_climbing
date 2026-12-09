# Sources and priority

**Rule:** Aris Theodoropoulos' *Kalymnos Climbing Guidebook (revised 2025)* is the source of
truth. When the guidebook has a value (crag name, location, parking, approach path or time),
it overrides every other source. Other sources only fill gaps the guidebook leaves.

| Rank | Source key | What it gives | Folder |
|---|---|---|---|
| 1 | `guidebook_2025` | names, sector order, parking, approaches, times | `data/interim/guidebook_2025/` |
| 2 | `field_gps` | our own GPX tracks / waypoints on the island | `data/interim/field_gps/` |
| 3 | `satellite_trace` | shapes drawn in QGIS on imagery | `data/interim/satellite_trace/` |
| 4 | `boltbeta` | sector names, route counts (no geometry) | `data/reference/sectors_boltbeta.csv` |
| 5 | `osm` | automatic draft from OpenStreetMap (ODbL) | `data/interim/osm/` (made by `scripts/osm_extract.py`) |

The ranks live in `SOURCE_RANK` in `scripts/common.py`; `scripts/build_layers.py` applies them.

## How the merge works (`build_layers.py`)

- **Crags**, per `crag_id`: the geometry comes from the best-ranked source that has one.
  Each attribute comes from the best-ranked source where it is filled. `geometry_source`
  and `sources_all` record where each value came from.
- **Which OSM features are crags** (`osm_extract.py`): anything tagged `climbing=crag` (or a
  `sport=climbing` way), plus a named `natural=cliff`, named cave entrance or `sport=climbing` feature
  **only if its name exactly matches a guidebook crag, sub-sector or alias** in
  `data/reference/guidebook_aliases.csv` (many crags are mapped only as a named cliff; the cliffs
  come from `data/raw/osm/osm_cliffs_<date>.json`). Unrelated cliffs stay out. Geometry, best first:
  outline > cliff line + 12 m > hull of route points + 12 m > point + 25 m (`geom_method`).
- **Crag candidates** (`crag_candidates.py`) are not a source and are never merged: they only
  show where to look for guidebook crags that have no shape. A confirmed candidate enters through a
  real source (satellite trace, field GPS, the guidebook/Aris).
- **Paths**, per crag: all paths from the best-ranked source that has any. A guidebook
  approach replaces every OSM path to that crag.
- **Parking**: all sources together, but a point within 40 m of a better-ranked point is dropped
  (`PARKING_DEDUP_M`, guidebook first), and a point is kept only if it serves a crag: listed in the
  source's own `serves` (the guidebook) or the start of a draft path (`draft_path_to`). Other OSM car
  parks stay in `data/interim/osm/parking.geojson` and are not part of the inventory.

## Adding a source

Put `crags.geojson` / `parking.geojson` / `paths.geojson` (WGS84, fields as in
`docs/schema.md`) in `data/interim/<source key>/` and rerun `scripts/build_layers.py`.
Use the same `crag_id` (slug of the name) so the source lines up with the others.
When guidebook names differ from Bolt Beta or OSM, add the old name to
`data/reference/name_aliases.csv` pointing at the guidebook name.

## Licences

- OSM-derived data is ODbL: credit "© OpenStreetMap contributors". Anything built from it
  and shared stays ODbL.
- Guidebook data is Aris' and Katie's work and supports the guidebook. Agree with them,
  in writing, what may be published and how it is credited, before it goes into a public map.
  If it has to stay closed, keep `guidebook_2025` out of the public export.
