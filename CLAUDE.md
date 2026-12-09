# Project notes: kalymnos_climbing

## Purpose (decided 2026-12-09)
An **inventory of every crag, approach path and parking spot on Kalymnos and Telendos**, to support
an official request to the **Municipality of Kalymnos and/or the Greek ministry** that these become
**protected areas**. The request will be filed by the Kalymnos climbing club (Rebolt Kalymnos /
Kalymnos Climbing Association) and/or the **Hellenic Mountaineering & Climbing Federation (EOOA,
eooa.gr)**, a member federation of the Hellenic Olympic Committee
(https://www.hoc.gr/en/members/mountaineering-climbing/).

**Priority: precision and transparency.** This is not a commercial or consumer app.

## Rules
1. Source of truth: Aris Theodoropoulos' *Kalymnos Climbing Guidebook (revised 2025)*, rank 1
   in `SOURCE_RANK` (`scripts/common.py`). It overrides every other source.
2. Every feature records where it came from (`source`), how it was made (`geom_method`) and
   when (`date_mapped`). Approximate or inferred geometry must be labelled as such, never shown as surveyed.
3. Keep the audit trail: raw (`data/raw/`, git-ignored) → as-printed transcriptions
   (`data/interim/<source>/*_raw.csv`) → parsed/derived files. Never edit derived files by hand.
4. One marimo notebook, `notebooks/map.py` (decided 2026-12-09): a single map with parking, paths,
   crags and only the ordinary cadastre parcels they touch (special properties, KAEK containing
   'ΕΚ': roads, stream beds, coastal zones, are left off the map), plus a per-crag checklist. A separate,
   clearly labelled layer shows terrain **candidates** for crags without a shape (`scripts/crag_candidates.py`);
   candidates never count as inventory until confirmed (imagery, field, or Aris). Keep it clear and
   simple for non-technical readers. Exported as a static site (`scripts/export_site.sh`) for review
   by Aris, Dimitris and the club.
5. Guidebook scans and description text are copyrighted: never commit or publish them.
6. Crag shapes: keep the OSM buffer method for now (cliff line + 12 m; decided 2026-12-09); extra area
   downhill of the wall to be decided later. theCrag data is for cross-checking by eye only (licence).
7. Don't use the guidebook's overview-map photo for locations. Crag pages print a `GPS` point
   = parking / approach start.
