# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo", "folium", "pandas"]
# ///
import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="Kalymnos climbing inventory: crags, parking, paths, land parcels")


@app.cell
def _():
    import io
    import json

    import folium
    import marimo as mo
    import pandas as pd
    return folium, io, json, mo, pd


@app.cell
def _(io, json, mo, pd):
    _base = mo.notebook_location() / "public" / "data"

    def _read(rel):
        loc = str(_base / rel)
        if loc.startswith("http"):  # running in the browser (WASM export)
            from pyodide.http import open_url

            return open_url(loc).read()
        with open(loc, encoding="utf-8") as fh:
            return fh.read()

    sources = json.loads(_read("sources.json"))
    crags = json.loads(_read("crags.geojson"))
    parking = json.loads(_read("parking.geojson"))
    paths = json.loads(_read("paths.geojson"))
    _all_parcels = json.loads(_read("ktimatologio/parcels_near_features.geojson"))
    parcels = {"type": "FeatureCollection",
               "features": [f for f in _all_parcels["features"]
                            if f["properties"]["touched"] and not f["properties"]["special_property"]]}
    # Ordinary parcels only: the cadastre's special properties (ΕΚ: roads, stream beds, coastal
    # zones...) are left out of this map; they are still listed in overlaps.csv.
    ov = pd.read_csv(io.StringIO(_read("ktimatologio/overlaps.csv")), dtype={"kaek": str}).fillna("")
    ov = ov[(ov.feature_type != "") & (ov.special_property.astype(str) != "True")]
    gb = pd.read_csv(io.StringIO(_read("guidebook_2025/crags.csv")), dtype={"gb_id": str}).fillna("")
    xw = pd.read_csv(io.StringIO(_read("guidebook_2025/crosswalk.csv")), dtype={"gb_id": str}).fillna("")
    candidates = json.loads(_read("dem/crag_candidates.geojson"))  # possible crag locations, NOT inventory
    return candidates, crags, gb, ov, parcels, parking, paths, sources, xw


@app.cell
def _(mo, sources):
    _g, _k = sources["guidebook_2025"], sources["ktimatologio"]
    mo.md(f"""
    # Kalymnos & Telendos climbing inventory

    Every crag, its parking and its approach path, and the **land parcels** (Hellenic Cadastre)
    that they touch. Made for Rebolt Kalymnos as the basis of a request to protect these places.
    **Work in progress: check the labels before quoting anything.**

    | On the map | Where it comes from | How sure |
    |---|---|---|
    | <span style="color:{_g['colour']}">●</span> **Parking** | the guidebook ({_g['label']}): the GPS point on each crag page, or the coordinates in the app | as printed, not surveyed; **hollow dot = inferred** (no coordinate printed, see notes) |
    | **Crags** (polygons) | OpenStreetMap | **dashed outline = approximate shape** (a buffer around the cliff line or the route start points) |
    | **Paths** (lines) | drawn along OpenStreetMap trails and roads from the parking to the crag | **all drafts**, to be replaced by walked GPS tracks; dashed = flagged for checking |
    | <span style="color:{sources['dem']['colour']}">▨</span> **Possible crags** (dotted; solid = steepest part) | terrain model (30 m) + the guidebook's walking time and wall direction, for guidebook crags that have no shape yet | **candidates only, NOT confirmed**: up to 5 per crag, #1 = most likely. Not counted anywhere; to be checked on imagery, in the field or by Aris |
    | **Parcels** | Hellenic Cadastre (Ktimatologio), {_k['status']} | only ordinary parcels that a parking dot, path or crag touches; roads, stream beds and other special properties (ΕΚ) are left out. The open data says nothing about who owns a parcel |

    Hover over anything for details. Choose a crag below the stats to zoom to it.
    """)
    return


@app.cell
def _(crags, mo, ov, parcels, parking, paths):
    _gbp = [f for f in parking["features"] if f["properties"]["source"] == "guidebook_2025"]
    mo.hstack([
        mo.stat(str(len(crags["features"])), label="crag shapes"),
        mo.stat(str(len(_gbp)), label="parking spots (guidebook)"),
        mo.stat(str(len(paths["features"])), label="draft paths"),
        mo.stat(str(len(parcels["features"])), label="land parcels touched"),
    ], justify="start", gap=2)
    return


@app.cell
def _(crags, mo):
    focus = mo.ui.dropdown(
        ["(whole island)"] + sorted(f["properties"]["name"] for f in crags["features"]),
        value="(whole island)", label="Zoom to crag",
    )
    focus
    return (focus,)


@app.cell
def _(candidates, crags, focus, folium, mo, ov, parcels, parking, paths, sources):
    _gb_col = sources["guidebook_2025"]["colour"]
    _crag_col, _path_col, _parcel_col = "#00b4d8", "#ffbe0b", "#f4f1de"

    # which features touch each parcel (for the parcel tooltip)
    _touch = {}
    for _r in ov[ov.feature_type != ""].itertuples():
        _touch.setdefault(_r.kaek, set()).add(f"{_r.feature_type[:-1]}: {_r.name or _r.feature_id}")
    _touch = {k: "; ".join(sorted(v)) for k, v in _touch.items()}
    for _f in parcels["features"]:
        _p = _f["properties"]
        _p["touched_by"] = _touch.get(_p["kaek"], "")
        _p["area_ha"] = round(_p["area_m2"] / 10000, 2)

    m = folium.Map(location=[36.99, 26.98], zoom_start=12, tiles=None, control_scale=True)
    folium.TileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Imagery © Esri, Maxar, Earthstar Geographics | Crags, paths © OpenStreetMap contributors (ODbL) | "
             "Parking © A. Theodoropoulos, Kalymnos Climbing Guidebook 2025 | Parcels © Hellenic Cadastre",
        name="Satellite",
    ).add_to(m)
    folium.TileLayer("OpenStreetMap", name="Street map", show=False).add_to(m)
    folium.TileLayer(
        "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", name="Topographic (contours)", show=False, max_zoom=17,
        attr="© OpenStreetMap contributors, SRTM | map style © OpenTopoMap (CC-BY-SA)",
    ).add_to(m)

    folium.GeoJson(
        parcels, name="Land parcels touched (Ktimatologio, excl. roads/ΕΚ)",
        style_function=lambda f: {"color": _parcel_col, "weight": 1.5, "fillColor": _parcel_col, "fillOpacity": 0.15},
        tooltip=folium.GeoJsonTooltip(["kaek", "area_ha", "touched_by"], aliases=["KAEK", "Area (ha)", "Touched by"]),
    ).add_to(m)

    _cand_col = sources["dem"]["colour"]
    folium.GeoJson(
        candidates, name="Possible crags: terrain candidates, NOT confirmed",
        style_function=lambda f: (
            {"color": _cand_col, "weight": 0, "fillColor": _cand_col, "fillOpacity": 0.45}
            if f["properties"]["part"].startswith("steepest") else
            {"color": _cand_col, "weight": 2, "dashArray": "2 4", "fillColor": _cand_col, "fillOpacity": 0.08}
        ),
        tooltip=folium.GeoJsonTooltip(
            ["status", "candidate_for", "part", "book_facing", "terrain_facing", "max_slope_deg",
             "dist_from_origin_m", "walk_origin", "book_walk", "area_ha", "osm_unnamed_cliff"],
            aliases=["", "Possible location of", "Part", "Book: wall faces", "Terrain faces", "Max slope (°)",
                     "Distance from walk start (m)", "Walk starts at", "Book: approach", "Area (ha)",
                     "Unnamed OSM cliff here"],
            max_width=420,
        ),
    ).add_to(m)

    folium.GeoJson(
        crags, name="Crags (dashed = approximate shape)",
        style_function=lambda f: {
            "color": _crag_col, "fillColor": _crag_col, "weight": 2, "fillOpacity": 0.4,
            "dashArray": None if f["properties"].get("geom_method") == "outline" else "4 3",
        },
        tooltip=folium.GeoJsonTooltip(["name", "geom_method", "source"], aliases=["Crag", "Shape", "Source"]),
    ).add_to(m)

    folium.GeoJson(
        paths, name="Approach paths, drafts (dashed = check)",
        style_function=lambda f: {"color": _path_col, "weight": 3, "opacity": 0.95,
                                  "dashArray": "7 6" if f["properties"].get("check") else None},
        tooltip=folium.GeoJsonTooltip(
            ["to_crag", "from_parking", "length_m", "book_walk_min", "check"],
            aliases=["To crag", "From parking", "Length (m)", "Guidebook walk (min)", "To check"],
        ),
    ).add_to(m)

    _pk = folium.FeatureGroup(name="Parking (guidebook; hollow = inferred)").add_to(m)
    for _f in parking["features"]:
        _p = _f["properties"]
        _inferred = bool(_p.get("serves_inferred")) and _p.get("serves_inferred") == _p.get("serves")
        _lon, _lat = _f["geometry"]["coordinates"]
        _tip = (f"<b>{_p['name']}</b><br>{_p.get('kind', '')}<br>"
                f"<small>{_p.get('geom_method', '')}"
                + (f"<br>inferred for: {_p['serves_inferred']}" if _p.get("serves_inferred") else "")
                + (f"<br>{_p['notes']}" if _p.get("notes") else "") + "</small>")
        folium.CircleMarker(
            [_lat, _lon], radius=6, color=_gb_col if _inferred else "white", weight=2.5 if _inferred else 2,
            fill=True, fill_color="white" if _inferred else _gb_col, fill_opacity=1,
            tooltip=folium.Tooltip(_tip, max_width=360),
        ).add_to(_pk)

    if focus.value != "(whole island)":
        _f = next(f for f in crags["features"] if f["properties"]["name"] == focus.value)
        m.fit_bounds(folium.GeoJson(_f).get_bounds(), max_zoom=17)

    folium.LayerControl(collapsed=False).add_to(m)
    mo.iframe(m.get_root().render(), height="700px")
    return


@app.cell
def _(mo):
    mo.md("""
    ## Checklist: every guidebook crag

    One row per crag in the guidebook (99: 61 in the book, 38 in the app only), then crags that
    OpenStreetMap has but the guidebook doesn't. **Parking**: `printed` / `inferred` / `missing`.
    **Crag shape** and **path**: how many we have (all still drafts). **Possible locations**: for
    crags without a shape, how many terrain candidates are on the map (unconfirmed). **Parcels**: ordinary cadastre
    parcels (not roads or other special properties) touched by this crag's parking, shape or path.
    """)
    return


@app.cell
def _(candidates, crags, gb, mo, ov, parking, paths, pd, xw):
    _shape_ids = {f["properties"]["crag_id"] for f in crags["features"]}
    _osm_of = xw[(xw.source == "osm") & (xw.gb_id != "")].groupby("gb_id").source_key.apply(list).to_dict()
    _path_of = {}
    for _f in paths["features"]:
        _path_of.setdefault(_f["properties"]["to_crag"], []).append(_f["properties"])
    _pk = {f["properties"]["parking_id"]: f["properties"] for f in parking["features"]}
    _parcels_of = ov[ov.feature_type != ""].groupby("feature_id").kaek.apply(set).to_dict()
    _cand_of = {}
    for _f in candidates["features"]:
        if _f["properties"]["part"].startswith("candidate"):
            for _c in _f["properties"]["candidate_for"].split("; "):
                _cand_of[_c.split(" ")[0]] = _cand_of.get(_c.split(" ")[0], 0) + 1

    rows = []
    for _, r in gb.iterrows():
        _ids = [c for c in _osm_of.get(r.gb_id, []) if c in _shape_ids]
        _pids = [p for p in r.parking_ids.split(";") if p]
        _inf = str(r.parking_inferred) == "True"
        _paths = [p for c in _ids for p in _path_of.get(c, [])]
        _kaek = set().union(*[_parcels_of.get(x, set()) for x in _ids + _pids + [p["path_id"] for p in _paths]])
        rows.append({
            "#": r.gb_id, "crag": r["name"], "island": r.island,
            "parking": "missing" if not _pids else ("inferred" if _inf else "printed"),
            "crag shapes": len(_ids), "paths": len(_paths),
            "paths flagged": sum(1 for p in _paths if p["check"]),
            "parcels": len(_kaek),
            "possible locations (unconfirmed)": _cand_of.get(r.gb_id, "") if not _ids else "",
        })
    _gb_osm = {c for v in _osm_of.values() for c in v}
    for _f in crags["features"]:
        _c = _f["properties"]["crag_id"]
        if _c in _gb_osm:
            continue
        _paths = _path_of.get(_c, [])
        _kaek = set().union(*[_parcels_of.get(x, set()) for x in [_c] + [p["path_id"] for p in _paths]])
        rows.append({"#": "", "crag": _f["properties"]["name"] + " (not in guidebook)",
                     "island": _f["properties"].get("island", ""), "parking": "n/a", "crag shapes": 1,
                     "paths": len(_paths), "paths flagged": sum(1 for p in _paths if p["check"]),
                     "parcels": len(_kaek)})
    table = pd.DataFrame(rows)
    mo.ui.table(table, page_size=25, selection=None)
    return


@app.cell
def _(mo, sources):
    _rows = [
        f"| {s['label']} | {s['provides']} | {s['licence']} |"
        for k, s in sources.items() if k in ("guidebook_2025", "osm", "ktimatologio", "dem", "esri_imagery", "opentopomap")
    ]
    mo.md("\n".join([
        "## Sources and licences", "",
        "| Source | Used for | Licence |", "|---|---|---|", *_rows, "",
        "Method, audit trail and raw transcriptions: see the project repository (`README.md`, `docs/`).",
    ]))
    return


if __name__ == "__main__":
    app.run()
