# Guidebook 2025 (rank 1: source of truth)

*Kalymnos Climbing Guidebook (revised 2025)*, Aris Theodoropoulos (and Katie Roussos). Printed copy only.

- `planner_raw.csv`: hand transcription of the crag index + Crag Planner (book pp. 4-15), as printed.
  99 crags. Book descriptions left out (copyright). `page_check = verify` = book page hard to read.
- `crags.csv`: parsed by `scripts/guidebook_planner.py` (walk minutes, boat, shade, season months, route totals).
- `crosswalk.csv`: every Bolt Beta sector and OSM crag → guidebook crag (`gb_id`), as crag or sub-sector.
  Hand-made links are in `data/reference/guidebook_aliases.csv`.

- `gps_raw.csv`: the `GPS` coordinate printed on each crag's opening page, as printed (crags 01-10 so far).
  These are **parking / approach-start points**, not crag locations: 9/10 lie within 17 m of a road and
  0.4-1.6 km from the crag, consistent with the walking times.
- `parking.geojson`: those points as parking spots; identical points merged (05+06, 08+09).

The overview map photo is not used for locations.
