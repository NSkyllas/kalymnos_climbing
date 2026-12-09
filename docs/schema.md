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
| `serves` | text | comma-separated `crag_id`s |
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
