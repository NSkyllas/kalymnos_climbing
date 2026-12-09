# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo", "folium", "pandas"]
# ///
import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="Kalymnos crags – step 4: cadastre land parcels")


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
    parcels = json.loads(_read("ktimatologio/parcels_near_features.geojson"))
    ov = pd.read_csv(io.StringIO(_read("ktimatologio/overlaps.csv")), dtype={"kaek": str}).fillna("")
    return crags, ov, parcels, parking, paths, sources


@app.cell
def _(mo, sources):
    _k = sources["ktimatologio"]
    mo.md(f"""
    # Kalymnos climbing map · step 4: land parcels (Ktimatologio)

    Background: the **Hellenic Cadastre parcels** ({_k['status']}). Each parcel has its
    **KAEK** code, the cadastre's parcel ID. Only parcels within 200 m of a crag, path or
    parking spot are shown. All overlaps are measured in the cadastre's own coordinate system
    (Greek Grid, EPSG:2100).

    - <span style="background:#ffd166;padding:0 4px">yellow parcel</span> = touched by at least one crag, path or parking spot
    - <span style="background:#e63946;color:white;padding:0 4px">red parcel</span> = **special property (ΕΚ)** in the cadastre, e.g. state/public or other special-status land; check what it is
    - white outline = other parcels nearby

    **Caution:** most crag shapes and all paths are still drafts (buffers and OSM-routed lines), so
    which parcels they touch will change once they are surveyed. Licence: {_k['licence']}.
    """)
    return


@app.cell
def _(mo, ov):
    _t = ov[ov.feature_type != ""]
    mo.hstack([
        mo.stat(str(_t.kaek.nunique()), label="parcels touched"),
        mo.stat(str(_t[_t.special_property.astype(str) == "True"].kaek.nunique()), label="…of which special property (ΕΚ)"),
        mo.stat(str(_t[_t.feature_type == "crags"].feature_id.nunique()), label="crags on parcels"),
        mo.stat(str(_t[_t.feature_type == "paths"].feature_id.nunique()), label="paths crossing parcels"),
    ], justify="start", gap=2)
    return


@app.cell
def _(crags, mo):
    focus = mo.ui.dropdown(
        ["(whole island)"] + sorted(f["properties"]["crag_id"] for f in crags["features"]),
        value="(whole island)", label="Zoom to crag", searchable=True,
    )
    focus
    return (focus,)


@app.cell
def _(crags, focus, folium, mo, parcels, parking, paths, sources):
    def _col(k):
        return sources.get(k, {}).get("colour", "#999")

    def _pstyle(f):
        p = f["properties"]
        if p["special_property"]:
            return {"color": "#e63946", "weight": 1.5, "fillColor": "#e63946", "fillOpacity": 0.35}
        if p["touched"]:
            return {"color": "#ffd166", "weight": 1.5, "fillColor": "#ffd166", "fillOpacity": 0.3}
        return {"color": "white", "weight": 0.8, "fillOpacity": 0}

    m = folium.Map(location=[36.99, 26.98], zoom_start=12, tiles=None, control_scale=True)
    folium.TileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Imagery © Esri, Maxar, Earthstar Geographics | Parcels © Hellenic Cadastre (Ktimatologio) | "
             "Crags, paths © OpenStreetMap contributors (ODbL) | Parking: Kalymnos Climbing Guidebook 2025",
        name="Satellite",
    ).add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap", show=False).add_to(m)
    folium.TileLayer(
        "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", name="OpenTopoMap (contours)", show=False, max_zoom=17,
        attr="© OpenStreetMap contributors, SRTM | map style © OpenTopoMap (CC-BY-SA)",
    ).add_to(m)
    folium.GeoJson(
        parcels, name="Cadastre parcels (Ktimatologio)", style_function=_pstyle,
        tooltip=folium.GeoJsonTooltip(["kaek", "area_m2", "special_property", "touched"],
                                      aliases=["KAEK", "Area (m²)", "Special property (ΕΚ)", "Touched by crag/path/parking"]),
    ).add_to(m)
    folium.GeoJson(
        crags, name=f"<span style='color:{_col('osm')}'>■</span> Crags",
        style_function=lambda f: {"color": _col(f["properties"].get("geometry_source")), "weight": 2, "fillOpacity": 0.5,
                                  "dashArray": None if f["properties"].get("geom_method") == "outline" else "4 3"},
        tooltip=folium.GeoJsonTooltip(["name", "geom_method"], aliases=["Crag", "Shape method"]),
    ).add_to(m)
    folium.GeoJson(
        paths, name="Approach paths (draft)",
        style_function=lambda f: {"color": _col(f["properties"]["parking_source"]), "weight": 3,
                                  "dashArray": "7 6" if f["properties"]["check"] else None},
        tooltip=folium.GeoJsonTooltip(["to_crag", "from_parking", "length_m"], aliases=["To crag", "From parking", "Length (m)"]),
    ).add_to(m)
    folium.GeoJson(
        parking, name="Parking",
        marker=folium.CircleMarker(radius=6, color="white", weight=2, fill=True, fill_opacity=1),
        style_function=lambda f: {"fillColor": _col(f["properties"]["source"])},
        tooltip=folium.GeoJsonTooltip(["parking_id", "source"], aliases=["Parking", "Source"]),
    ).add_to(m)
    if focus.value != "(whole island)":
        _fs = [f for f in crags["features"] if f["properties"]["crag_id"] == focus.value]
        _fs += [f for f in paths["features"] if f["properties"]["to_crag"] == focus.value]
        m.fit_bounds(folium.GeoJson({"type": "FeatureCollection", "features": _fs}).get_bounds(), max_zoom=18)
    folium.LayerControl(collapsed=False).add_to(m)
    mo.iframe(m.get_root().render(), height="680px")
    return


@app.cell
def _(mo):
    mo.md("""
    ## Which parcels each feature touches
    One row per feature × parcel. `overlap_m2` = crag area inside the parcel; `overlap_m` = path
    length inside the parcel. Filter by typing in the column headers.
    """)
    return


@app.cell
def _(focus, mo, ov):
    _t = ov if focus.value == "(whole island)" else ov[
        (ov.feature_id == focus.value) | ov.feature_id.str.endswith("__" + focus.value)]
    mo.ui.table(_t, page_size=15, selection=None)
    return


@app.cell
def _(mo):
    mo.md("""
    ---
    Draft for Rebolt Kalymnos, not for navigation or legal use as is. Parcels © Hellenic Cadastre
    (Ktimatologio), extract of 2026-12-04; reuse terms still to be confirmed.
    """)
    return


if __name__ == "__main__":
    app.run()
