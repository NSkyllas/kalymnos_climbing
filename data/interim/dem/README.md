# Terrain candidates for crags without a shape (derived; do not edit)

Made by `scripts/crag_candidates.py` on 2026-12-09. **Candidates only**: possible locations, to be
confirmed on imagery, in the field or by Aris. They are not part of the inventory (`data/geo/`).

- Terrain: Copernicus DEM GLO-30 (© DLR / Airbus, provided under COPERNICUS by the European Union
  and ESA; free licence), tiles in `data/raw/dem/` (git-ignored), downloaded from
  `https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_<N36|N37>_00_<E026|E027>_00_DEM/`.
- Rules: slope >= 30 deg; facing within 90 deg of the guidebook direction; within walk
  minutes x 70 m (min 300, max 2500 m) of the guidebook parking (Telendos: of
  its coastline, as the water taxi lands next to the crag; Pserimos: of its port); on the crag's own
  island; not within 15 m of an existing crag shape. Patches are ranked
  with an unnamed OSM cliff line first, then size; the top 5 per crag are kept.
- 133 candidate patches for 33 crags. No candidates: A07 Kardama: boat from Palionisos; the book gives no landing point; A38 Pserimos: no steep ground facing NW within reach (wall too small for 30 m cells?).
- validation on 60 crags we already have: real crag ranked #1 in 32, top 3 in 46, top 5 in 51, found at all in 58; ranked by size only (no OSM-cliff bonus): top 5 in 52.
  Only unnamed OSM cliffs count for the bonus, so the crags' own named cliffs do not help them here.
  Per-crag results in `validation.csv`.
- Limits: 30 m cells show where steep ground is, not the wall itself; small walls (under ~30 m
  high) and sea-level cliffs can be missed; reach is a straight line, not the walked path.
