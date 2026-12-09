# Data sources: in use and candidates

Rank = priority in `SOURCE_RANK` (`scripts/common.py`); lower wins. Updated 2026-12-09.

## In use

| Rank | Source | What we take | Status |
|---|---|---|---|
| 1 | Kalymnos Climbing Guidebook (revised 2025), A. Theodoropoulos | crag list (99), sub-sectors, approach times, route counts, exposure, shade, season; **GPS point per crag = parking / approach start** | planner + index transcribed; crag-page GPS for 01–61 (32 typed by hand); app parking coordinates for A01–A31 (A28 typed by hand; Telendos/Pserimos app crags print none, linked by inference) |
| 4 | Bolt Beta (boltbeta.org/kalymnos) | 123 sector names | names only; 118 linked to guidebook |
| 5 | OpenStreetMap (Overpass) | crag features, route start points, parking, roads and trails (routing network) | downloaded 2026-12-09 |
| – | Hellenic Cadastre (Ktimatologio) parcels | parcel outlines + KAEK, as background; which parcels each crag/path/parking touches (step 4) | South Aegean shapefile, extract 2026-12-04 (`data/raw/ktimatologio/periferia_notiou_egaiou.zip`, 161 MB, git-ignored) + Kalymnos AOI polygon drawn on maps.ktimatologio.gr; **reuse terms to check** |
| – | Esri World Imagery / OSM tiles / OpenTopoMap | basemaps only | live tiles; OpenTopoMap = contours + hillshade (CC-BY-SA) |

## Planned / to collect

| Source | Would give | Rank | Notes |
|---|---|---|---|
| Photos of book page 32 and the app's A28 screen | evidence for the two hand-typed coordinates | 1 | optional, for the audit trail |
| Own GPS (field_gps) | walked approach tracks, parking waypoints, crag outlines | 2 | GPX from phone; best precision we can get |
| Satellite tracing in QGIS | crag outlines, paths | 3 | imagery licence to check (see official_requirements.md §5) |
| Climb Kalymnos app (Aris/Katie) | crag locations (parking is done from Approach-tab screenshots, 2026-12-09); access for A32–A38 | 1 | ask Aris for an export |
| Copernicus DEM GLO-30 (open, AWS public bucket) | elevation → climb per path, better walk-time estimates, slope | **used 2026-12-09** for crag candidates (`scripts/crag_candidates.py`) | 30 m resolution; free licence |
| Natura 2000 sites (EEA, open) | existing protected areas overlapping crags | – | context for the protection request |
| Ktimatologio orthophotos (open WMS `gis.ktimanet.gr/wms/wmsopen/wmsserver.aspx`, layer BASEMAP) | official aerial photos | – | works from scripts/QGIS in EPSG:4326 or 2100, but the server sends an error page to web browsers, so it can't be a notebook basemap. Use in QGIS for tracing |
| Archaeological sites (Ministry of Culture / OSM `historic=*`) | overlaps (Kastri, Palace, Hora castle…) | – | context |
| theCrag / 27crags | crag coordinates | – | restrictive licences; only to cross-check, not to copy |

## Links checked 2026-12-09

| Link | What it is | Result | Usable for us? |
|---|---|---|---|
| https://services.thebmc.co.uk/modules/rad/ | British Mountaineering Council, Regional Access Database (crag access/conservation notes, UK) | **blocked automated access (HTTP 403)**; not read | Not as data (UK only, as far as we know, unverified). Possibly a **model** for how an official access/protection inventory is structured. Check by hand in a browser |
| https://openclimbing.org/relation/18501916 | OpenClimbing.org = a climbing viewer on top of OpenStreetMap. The link is OSM relation 18501916 "Comic Tree" (1 cliff node), part of OSM climbing area 18501918 "Kalymnos" | read | **Already in our data**: relation 18501918 groups 18 crag relations + 1 way (Arginonta, Dodoni, Iliada, School, Milianos, Gerakios…), all in our OSM download (`data/raw/osm/`). Nothing new; same ODbL licence |
| https://www.wikiloc.com/… (Kalymnos map) | Wikiloc: user-uploaded GPS tracks (hiking, climbing approaches) | **blocked automated access (HTTP 403)**; not read | Potentially useful as **reference tracks** to compare our draft paths, but tracks belong to their uploaders; GPX download usually needs an account. Don't copy tracks into the inventory without the uploader's permission. Check by hand |
| https://www.thecrag.com/en/home | theCrag: crowd-sourced crag/route database; per area a point, bounding box and 'fence' polygon (the rectangles on its map) | API docs read 2026-12-09 (pasted by the user); screenshots compared by eye | API closed to non-commercial apps; key needs a signed agreement; **no storing or caching of its data** unless negotiated; content CC BY-NC-SA, third-party publisher content under its own copyright. Its boxes are coarse (~80-90 m deep, some far too big) but list walls OSM lacks. Use: cross-check by eye only; anything more needs written permission (request via Rebolt/EOOA) |
| https://reboltkalymnos.org/who-we-are/ | Rebolt Kalymnos team page | read earlier (2026-12-09) | Context only: people and roles (Aris = guidebook author; Dimitris = outreach). No geodata |
