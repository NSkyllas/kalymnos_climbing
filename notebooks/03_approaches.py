# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo", "folium", "pandas"]
# ///
import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="Kalymnos crags – step 3: draft approach paths")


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
    gb = pd.read_csv(io.StringIO(_read("guidebook_2025/crags.csv")), dtype={"gb_id": str})
    pt = pd.DataFrame([f["properties"] for f in paths["features"]]).fillna("")
    return crags, gb, parking, paths, pt, sources


@app.cell
def _(mo, sources):
    _g, _o = sources["guidebook_2025"], sources["osm"]
    mo.md(f"""
    # Kalymnos climbing map · step 3: draft approach paths

    For each crag, a path is drawn from a parking spot to the foot of the crag:

    - **Start point:** the guidebook's GPS point for that crag
      (<span style="color:{_g['colour']}">● magenta</span>) when we have it,
      otherwise the nearest parking spot along the network: a guidebook spot that serves
      another crag, or an OpenStreetMap car park (<span style="color:{_o['colour']}">● blue</span>)
      more than 40 m from every guidebook spot (closer than that, the guidebook point wins).
    - **Route:** the shortest walk along OSM roads and trails (roads count 3× so trails are
      preferred). **Line colour = where the start point comes from**; the line itself always
      follows OSM.
    - **Checks:** the length is compared with the guidebook's walking time (a plausible average is
      1.5–5 km/h), and any straight gap between parking/crag and the trail network is measured.
      Dashed lines have at least one reason for doubt.

    These are **drafts** to be replaced by walked GPS tracks; nothing here is surveyed.
    """)
    return


@app.cell
def _(mo, pt):
    _gbp = pt[pt.start_method == "guidebook_parking"]
    mo.hstack([
        mo.stat(str(len(pt)), label="draft paths"),
        mo.stat(str(len(_gbp)), label="start at guidebook parking"),
        mo.stat(str(int((_gbp.check == "").sum())), label="…of which pass every check"),
        mo.stat(str(int((pt.check != "").sum())), label="flagged for checking"),
    ], justify="start", gap=2)
    return


@app.cell
def _(mo, pt):
    show = mo.ui.dropdown(
        ["All paths", "Start at guidebook parking", "Flagged", "Not flagged"], value="All paths", label="Show",
    )
    focus = mo.ui.dropdown(["(whole island)"] + sorted(pt.to_crag), value="(whole island)", label="Zoom to crag", searchable=True)
    mo.hstack([show, focus], justify="start", gap=2)
    return focus, show


@app.cell
def _(crags, focus, folium, mo, parking, paths, show, sources):
    def _col(k):
        return sources.get(k, {}).get("colour", "#999")

    def _keep(p):
        return {
            "All paths": True,
            "Start at guidebook parking": p["start_method"] == "guidebook_parking",
            "Flagged": bool(p["check"]),
            "Not flagged": not p["check"],
        }[show.value]

    _sel = [f for f in paths["features"] if _keep(f["properties"])]
    m = folium.Map(location=[36.99, 26.98], zoom_start=12, tiles=None, control_scale=True)
    folium.TileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Imagery © Esri, Maxar, Earthstar Geographics | Network, crags © OpenStreetMap contributors (ODbL) | "
             "Parking points: Kalymnos Climbing Guidebook 2025",
        name="Satellite",
    ).add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap", show=False).add_to(m)
    folium.TileLayer(
        "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", name="OpenTopoMap (contours)", show=False, max_zoom=17,
        attr="© OpenStreetMap contributors, SRTM | map style © OpenTopoMap (CC-BY-SA)",
    ).add_to(m)

    folium.GeoJson(
        crags, name=f"<span style='color:{_col('osm')}'>■</span> Crags · OpenStreetMap",
        style_function=lambda f: {"color": _col(f["properties"].get("geometry_source")), "weight": 2, "fillOpacity": 0.4,
                                  "dashArray": None if f["properties"].get("geom_method") == "outline" else "4 3"},
        tooltip=folium.GeoJsonTooltip(["name", "geom_method"], aliases=["Crag", "Shape method"]),
    ).add_to(m)
    if _sel:
        folium.GeoJson(
            {"type": "FeatureCollection", "features": _sel},
            name="Approach paths (colour = start point source)",
            style_function=lambda f: {"color": _col(f["properties"]["parking_source"]), "weight": 4, "opacity": 0.95,
                                      "dashArray": "7 6" if f["properties"]["check"] else None},
            tooltip=folium.GeoJsonTooltip(
                ["to_crag", "gb_id", "from_parking", "parking_source", "length_m", "footpath_m", "road_m",
                 "book_walk_min", "implied_kmh", "start_gap_m", "end_gap_m", "check"],
                aliases=["To crag", "Guidebook #", "From parking", "Parking from", "Length (m)", "On trails (m)",
                         "On roads (m)", "Guidebook walk (min)", "Implied km/h", "Parking→network gap (m)",
                         "Network→crag gap (m)", "Check"],
            ),
        ).add_to(m)
    for _src in ("guidebook_2025", "osm"):
        _f = [f for f in parking["features"] if f["properties"]["source"] == _src]
        if _f:
            folium.GeoJson(
                {"type": "FeatureCollection", "features": _f},
                name=f"<span style='color:{_col(_src)}'>●</span> Parking · {sources[_src]['label']}",
                marker=folium.CircleMarker(radius=7, color="white", weight=2, fill=True, fill_color=_col(_src), fill_opacity=1),
                tooltip=folium.GeoJsonTooltip(["parking_id", "name", "source"], aliases=["Parking", "Name", "Source"]),
            ).add_to(m)
    if focus.value != "(whole island)":
        _fs = [f for f in paths["features"] if f["properties"]["to_crag"] == focus.value]
        _fs += [f for f in crags["features"] if f["properties"]["crag_id"] == focus.value]
        m.fit_bounds(folium.GeoJson({"type": "FeatureCollection", "features": _fs}).get_bounds(), max_zoom=17)
    folium.LayerControl(collapsed=False).add_to(m)
    mo.vstack([
        mo.md(f"**{len(_sel)} paths shown.** Solid = no flags, dashed = check the reason in the tooltip or table."),
        mo.iframe(m.get_root().render(), height="640px"),
    ])
    return


@app.cell
def _(mo):
    mo.md("""
    ## Path checklist
    One row per draft path. `implied_kmh` = path length ÷ guidebook walking time (middle of the range).
    Gaps are straight lines that are not on any mapped trail.
    """)
    return


@app.cell
def _(gb, mo, pt):
    _t = pt.merge(gb[["gb_id", "name"]].rename(columns={"name": "guidebook_name"}), on="gb_id", how="left")
    mo.ui.table(
        _t[["gb_id", "guidebook_name", "to_crag", "start_method", "from_parking", "length_m", "footpath_m", "road_m",
            "book_walk_min", "implied_kmh", "start_gap_m", "end_gap_m", "check"]].sort_values(["start_method", "gb_id"]),
        page_size=15, selection=None,
    )
    return


@app.cell
def _(crags, mo, pt):
    _missing = sorted({f["properties"]["name"] for f in crags["features"]} -
                      {f["properties"]["name"] for f in crags["features"] if f["properties"]["crag_id"] in set(pt.to_crag)})
    mo.md(f"**Crags with a shape but no draft path ({len(_missing)}):** " + ", ".join(_missing) +
          ". These are usually more than 150 m from any mapped trail, or have no parking spot reachable.")
    return


@app.cell
def _(mo):
    mo.md("""
    ---
    Draft for Rebolt Kalymnos. Not for navigation. Trail network © OpenStreetMap contributors (ODbL);
    parking points and walking times from *Kalymnos Climbing Guidebook (revised 2025)*, A. Theodoropoulos.
    """)
    return


if __name__ == "__main__":
    app.run()
