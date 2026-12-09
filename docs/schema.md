# Layer schema (draft)

All layers: GeoJSON, WGS84 (EPSG:4326). Draft fields, to be confirmed with Rebolt Kalymnos.

## crags.geojson — Polygon

| Field | Type | Notes |
|---|---|---|
| `crag_id` | text | slug, unique, e.g. `grande_grotta` |
| `name` | text | as on Bolt Beta / the guidebook |
| `name_gr` | text | Greek name, if any |
| `area` | text | e.g. Arginonta, Skalia, Telendos |
| `n_routes` | int | from Bolt Beta "total" |
| `aspect` | text | N/NE/E/... (shade planning) |
| `source` | text | GPS survey, satellite trace, guidebook, ... |
| `date_mapped` | date | |
| `notes` | text | |

## parking.geojson — Point

| Field | Type | Notes |
|---|---|---|
| `parking_id` | text | unique |
| `name` | text | |
| `serves` | text | comma-separated `crag_id`s (guidebook layer: `;`-separated `gb_id`s) |
| `kind` | text | guidebook layer: approach start (crag page GPS) / parking (app) / alternative parking (app) / approach start (app) / boat departure (app) |
| `serves_inferred` | text | guidebook layer: crags in `serves` linked by inference, not printed (see `data/reference/guidebook_parking_inferred.csv`) |
| `printed_in` | text | guidebook layer: `book`, `app` or both |
| `geom_method` | text | how the point was made, e.g. coordinate transcribed as printed (not surveyed) |
| `draft_path_to` | text | merged layer: `;`-separated `crag_id`s whose draft approach path starts here |
| `capacity` | int | approx. number of cars/scooters, optional |
| `source`, `date_mapped`, `notes` | | |

## crag_candidates.geojson — Polygon (review only, `data/interim/dem/`; NOT inventory)

Made by `scripts/crag_candidates.py`; rules and validation in `data/interim/dem/README.md`.
Two features per candidate patch: the whole area (slope >= 30°) and its steepest part (>= 40°).

| Field | Type | Notes |
|---|---|---|
| `candidate_id` | text | `cand_<gb_id>-<rank>[_...]`; a patch can be a candidate for several crags |
| `status` | text | always "CANDIDATE: not confirmed, not part of the inventory" |
| `candidate_for` | text | `<gb_id> <name> (#rank of n)`, `;`-separated |
| `best_rank` | int | 1 = most likely |
| `part` | text | candidate area / steepest part |
| `book_facing`, `terrain_facing` | text | wall direction printed in the guidebook vs mean downhill direction of the patch |
| `book_walk`, `walk_origin`, `dist_from_origin_m`, `reach_m` | | walk used to bound the search |
| `area_ha`, `max_slope_deg`, `mean_slope_deg` | number | from the 30 m terrain model |
| `osm_unnamed_cliff` | text | unnamed OSM cliff ways inside the patch (supporting evidence) |
| `geom_method`, `source`, `date_mapped` | | |

## paths.geojson — LineString

| Field | Type | Notes |
|---|---|---|
| `path_id` | text | unique |
| `from_parking` | text | `parking_id` |
| `to_crag` | text | `crag_id` |
| `length_m` | int | computed by script |
| `walk_min` | int | approach time, from guidebook or measured |
| `difficulty` | text | easy / steep / scramble |
| `source`, `date_mapped`, `notes` | | |
