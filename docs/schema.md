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
