# Guidebook 2025 (rank 1: source of truth)

*Kalymnos Climbing Guidebook (revised 2025)*, Aris Theodoropoulos (and Katie Roussos). Printed copy only.

- `planner_raw.csv`: hand transcription of the crag index + Crag Planner (book pp. 4-15), as printed.
  99 crags. Book descriptions left out (copyright). `page_check = verify` = book page hard to read.
- `crags.csv`: parsed by `scripts/guidebook_planner.py` (walk minutes, boat, shade, season months, route totals).
- `crosswalk.csv`: every Bolt Beta sector and OSM crag → guidebook crag (`gb_id`), as crag or sub-sector.
  Hand-made links are in `data/reference/guidebook_aliases.csv`.

- `gps_raw.csv`: the `GPS` coordinate printed on each crag's opening page, as printed (crags 01-61;
  32 Spartan Wall typed in by hand from the book on 2026-12-09, no photo: `scan` says so). These are **parking / approach-start points**, not crag
  locations: all lie within 32 m of an OSM road or path. Many crags share one point. All Telendos crags
  (51-61) print 36.990969, 26.931268, which is on Kalymnos at Myrties (probably the Telendos boat; not checked).
- `app_access_raw.csv`: coordinates printed in the guidebook **app**'s Approach tab for the app-only
  crags (A01-A38), as printed, one row per coordinate. `role`: `parking`, `parking_alt` (alternative
  approach), `approach_start`, `boat_departure`, `waypoint` (a turn-off, not used as parking) or `none`
  (no coordinate: Telendos and Pserimos app crags, reached by boat). `notes` are our own short labels;
  the app's description text is copyrighted and not copied. A28 Cross was typed in by hand from the app (no screenshot).
- `parking.geojson`: both files as parking / approach-start points (`printed_in` = book / app);
  points within 10 m merged across both, e.g. 02 Kastri + A02 Sophie. Crags with no printed
  coordinate can be linked to another crag's spot by hand in
  `data/reference/guidebook_parking_inferred.csv` (Telendos app crags A32-A37 → the Myrties point of
  51-61); they are listed in `serves_inferred` and `crags.csv` has `parking_inferred = True`.
  A row with `lat`/`lon` instead adds a point located from another source: A38 Pserimos → the
  Pothia ferry terminal (OSM node 3131766303, also the Kalymnos end of the OSM Kalymnos-Pserimos
  ferry route); `geom_method` says so. All 99 guidebook crags now have parking.

Both transcriptions were read by eye from the photos (`data/raw/guidebook_2025/scans/`, indexed in
`data/reference/guidebook_2025_scans.csv` with the original WhatsApp file names) and cross-checked
with two OCR engines (tesseract, macOS Vision); all digits agree.

The overview map photo is not used for locations.
