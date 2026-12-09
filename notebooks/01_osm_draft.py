# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo", "folium", "pandas"]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(
    width="full",
    app_title="Kalymnos crags – step 1: OpenStreetMap draft",
)


@app.cell
def _():
    import json

    import folium
    import marimo as mo
    import pandas as pd

    return folium, json, mo, pd


@app.cell
def _(json, mo, pd):
    _base = mo.notebook_location() / "public" / "data"

    def _read(rel):
        loc = str(_base / rel)
        if loc.startswith("http"):  # running in the browser (WASM export)
            from pyodide.http import open_url

            return open_url(loc).read()
        with open(loc, encoding="utf-8") as fh:
            return fh.read()

    def load_geojson(rel):
        return json.loads(_read(rel))

    crags = load_geojson("crags.geojson")
    parking = load_geojson("parking.geojson")
    paths = load_geojson("paths.geojson")
    route_nodes = load_geojson("osm/route_nodes.geojson")
    import io

    coverage = pd.read_csv(io.StringIO(_read("coverage.csv")))
    return coverage, crags, parking, paths, route_nodes


@app.cell
def _(mo):
    mo.md("""
    # Kalymnos climbing map · step 1: what OpenStreetMap already has

    A volunteer map for **Rebolt Kalymnos**: crags (polygons), parking (points) and
    approach paths (lines) for Kalymnos and Telendos.

    **Source priority** (lower number wins whenever both have data):
    1. *Kalymnos Climbing Guidebook (revised 2025)*, Aris Theodoropoulos: **source of truth**
    2. Our own GPS tracks
    3. Traced on satellite imagery
    4. Bolt Beta (sector names only)
    5. OpenStreetMap: the automatic first draft shown here

    Everything on this page is still the OSM draft, waiting for guidebook data to correct and
    replace it. Crag shapes are approximate: when OSM only has a line along the cliff foot,
    or the route start points, the crag is a 12 m buffer around them. Paths are the
    shortest walk on OSM roads and trails from the nearest OSM parking spot; many real
    roadside parking spots are not in OSM yet, so long paths are flagged for checking.
    """)
    return


@app.cell
def _(coverage, mo, parking, paths):
    _bb = coverage[coverage.in_boltbeta]
    mo.hstack(
        [
            mo.stat(f"{int(_bb.has_geometry.sum())} / {len(_bb)}", label="Bolt Beta sectors with a crag shape"),
            mo.stat(f"{int(_bb.has_path.sum())} / {len(_bb)}", label="…with an approach path"),
            mo.stat(str(int((~coverage.in_boltbeta).sum())), label="extra OSM crags (not on Bolt Beta)"),
            mo.stat(str(len(parking["features"])), label="parking spots"),
            mo.stat(str(len(paths["features"])), label="paths"),
        ],
        justify="start",
        gap=2,
    )
    return


@app.cell
def _(crags, mo):
    color_by = mo.ui.dropdown(
        {
            "How the shape was made": "geom_method",
            "Name match to Bolt Beta": "matched_by",
            "Path status": "path_status",
            "Island": "island",
        },
        value="How the shape was made",
        label="Colour crags by",
    )
    show = mo.ui.multiselect(
        ["Crags", "Parking", "Paths", "Route start points (OSM)"],
        value=["Crags", "Parking", "Paths"],
        label="Layers",
    )
    _names = sorted(f["properties"]["name"] for f in crags["features"])
    focus = mo.ui.dropdown(["(whole island)"] + _names, value="(whole island)", label="Zoom to crag", searchable=True)
    mo.hstack([color_by, show, focus], justify="start", gap=2)
    return color_by, focus, show


@app.cell
def _(color_by, crags, focus, folium, mo, parking, paths, route_nodes, show):
    PALETTE = ["#2a9d8f", "#e9c46a", "#f4a261", "#e76f51", "#264653", "#8ab17d", "#b5838d", "#6d597a"]
    _key = color_by.value
    _cats = sorted({str(f["properties"].get(_key, "")) for f in crags["features"]})
    _col = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(_cats)}

    m = folium.Map(location=[36.99, 26.98], zoom_start=12, tiles=None, control_scale=True)
    folium.TileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Imagery © Esri, Maxar, Earthstar Geographics | Crag &amp; path data © OpenStreetMap contributors (ODbL)", name="Satellite",
    ).add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap", show=False).add_to(m)

    if "Crags" in show.value:
        folium.GeoJson(
            crags,
            name="Crags",
            style_function=lambda f: {
                "color": _col[str(f["properties"].get(_key, ""))],
                "fillColor": _col[str(f["properties"].get(_key, ""))],
                "weight": 2, "fillOpacity": 0.45,
            },
            tooltip=folium.GeoJsonTooltip(
                ["name", "island", "geom_method", "matched_by", "path_status", "osm_names"],
                aliases=["Crag", "Island", "Shape from", "Name match", "Path", "OSM name(s)"],
            ),
        ).add_to(m)
    if "Paths" in show.value:
        folium.GeoJson(
            paths,
            name="Paths",
            style_function=lambda f: {
                "color": "#ffd166" if f["properties"]["check"] == "ok" else "#ef476f",
                "weight": 3, "dashArray": None if f["properties"]["check"] == "ok" else "6 6",
            },
            tooltip=folium.GeoJsonTooltip(
                ["to_crag", "from_parking", "length_m", "footpath_m", "road_m", "walk_min_est", "check"],
                aliases=["To crag", "From parking", "Length (m)", "On trails (m)", "On roads (m)", "Walk (min, est.)", "Check"],
            ),
        ).add_to(m)
    if "Parking" in show.value:
        folium.GeoJson(
            parking,
            name="Parking",
            marker=folium.CircleMarker(radius=6, color="white", weight=2, fill=True, fill_color="#118ab2", fill_opacity=1),
            tooltip=folium.GeoJsonTooltip(["parking_id", "name", "source"], aliases=["Parking", "Name", "Source"]),
        ).add_to(m)
    if "Route start points (OSM)" in show.value:
        folium.GeoJson(
            route_nodes,
            name="Route start points",
            marker=folium.CircleMarker(radius=2, color="#ffffff", weight=0, fill=True, fill_opacity=0.9),
            tooltip=folium.GeoJsonTooltip(["name", "grade"], aliases=["Route", "Grade"]),
        ).add_to(m)

    if focus.value != "(whole island)":
        _f = next(f for f in crags["features"] if f["properties"]["name"] == focus.value)
        _g = folium.GeoJson(_f)
        m.fit_bounds(_g.get_bounds(), max_zoom=18)

    folium.LayerControl(collapsed=False).add_to(m)
    _legend = " ".join(
        f'<span style="display:inline-block;width:12px;height:12px;background:{c};margin:0 4px 0 12px;border-radius:2px"></span>{k}'
        for k, c in _col.items()
    )
    mo.vstack([
        mo.Html(f"<div style='font-size:13px'><b>{color_by.selected_key}:</b>{_legend}</div>"),
        mo.iframe(m.get_root().render(), height="640px"),
    ])
    return


@app.cell
def _(mo):
    mo.md("""
    ## Sector checklist
    One row per Bolt Beta sector, plus the crags OSM has that Bolt Beta doesn't list.
    Filter on `has_geometry = false` to see what is still missing. Those need
    guidebook data or tracing.
    """)
    return


@app.cell
def _(coverage, mo):
    mo.ui.table(coverage, page_size=15, selection=None)
    return


@app.cell
def _(mo):
    mo.md("""
    ## Name matches to confirm with Aris
    These OSM names were mapped to a Bolt Beta sector by hand (`data/reference/name_aliases.csv`).
    `check` rows are guesses; the guidebook name is final.
    """)
    return


@app.cell
def _(crags, mo, pd):
    _rows = [
        {k: f["properties"][k] for k in ("name", "osm_names", "matched_by", "island")}
        for f in crags["features"]
        if f["properties"]["matched_by"] != "exact"
    ]
    mo.ui.table(pd.DataFrame(_rows).sort_values(["matched_by", "name"]), page_size=15, selection=None)
    return


@app.cell
def _(mo):
    mo.md("""
    ---
    Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL);
    sector names from [Bolt Beta](https://boltbeta.org/kalymnos); imagery © Esri.
    Draft for [Rebolt Kalymnos](https://reboltkalymnos.org/). Not for navigation.
    """)
    return


if __name__ == "__main__":
    app.run()
