# Official submission: open issues (for later)

The final goal is an official request to the Municipality of Kalymnos and/or the Greek ministry to
protect the climbing areas, filed by the Kalymnos club (Rebolt Kalymnos / Kalymnos Climbing
Association) and/or the Hellenic Mountaineering & Climbing Federation (EOOA, eooa.gr). The current
work builds a **first draft version**. These points must be settled before anything is submitted.
Collected 2026-12-09.

## 1. Precision and provenance of every feature
- Every feature needs: source, method (surveyed / guidebook coordinate / traced on imagery /
  estimated), date, who checked it, and an accuracy estimate in metres.
- Approximate geometry (today most OSM crag shapes are 12–25 m buffers I generated; paths are
  shortest-route guesses) must be clearly labelled and **replaced** before submission:
  - crag outlines: GPS survey on site or tracing on imagery, checked by Aris;
  - approach paths: walked with GPS or confirmed on site;
  - the 35 crags without any shape: terrain candidates (`data/interim/dem/`) narrow the search,
    but each must be confirmed and traced before it counts.
- A verification status per feature (draft → checked → confirmed by the club).

## 2. Formats authorities expect
- GeoPackage and/or Shapefile, in the Greek national grid **EGSA87 / EPSG:2100**, plus WGS84.
- Data dictionary (every field explained), metadata (sources, dates, methods, licences), change log.
- One reference sheet per crag: number, name, sub-sectors, parking, approach, area (m²), path
  length, sources, photos.
- Printable overview maps at fixed scales.

## 3. What exactly is to be protected
- Cliff footprint only, or cliff + buffer + approach-path corridor + parking? Buffer width?
- Area (m²) per crag polygon and length per path must be measured properly (in EPSG:2100).
- Overlap with existing designations: Natura 2000, archaeological sites (e.g. Kastri, Palace,
  Hora castle), forest land, coastal zone, land ownership (cadastre / Ktimatologio).

## 4. What the authorities want
- Ask the club / EOOA: is there a template or precedent (other Greek climbing areas)?
  Which body decides (municipality, region of South Aegean, ministry of environment, culture)?
- Required documents: map + coordinate list? Application form? Supporting letters?

## 5. Rights and licences
- Guidebook data (coordinates, crag list, numbers) needs **Aris' written permission** for official use;
  guidebook scans and description text are never redistributed.
- OpenStreetMap-derived data is ODbL: credit "© OpenStreetMap contributors"; derived databases stay ODbL.
- Satellite imagery used for tracing: check that the imagery licence allows derived vector data
  (Esri World Imagery terms; or use open imagery such as Copernicus/Sentinel or Greek orthophotos
  from Ktimatologio).
- Bolt Beta data: ask before reusing beyond names.

## 6. Process
- Freeze a versioned dataset (git tag) for each submission; keep the audit trail
  raw → transcribed → derived reproducible with the scripts in `scripts/`.

## Notes added 2026-12-09

- **Cadastre (Ktimatologio):** step 4 lists the KAEK parcels each crag, path and parking touches
  (`data/interim/ktimatologio/overlaps.csv`). Before the letter: confirm the cadastre's terms for
  reusing/redistributing parcel data, and find out what the **ΕΚ (special property)** parcels are
  (33 touched; they look like road and coastal strips). Overlaps are only as good as our draft
  geometry and must be redone on surveyed shapes.
- **Repo hygiene (resolved 2026-12-09):** a zip of guidebook page photos and the cadastre-derived
  files had been pushed; both were removed from git history (force-push) and are now in `.gitignore`.
