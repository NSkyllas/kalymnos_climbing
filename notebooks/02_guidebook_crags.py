# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo", "folium", "pandas"]
# ///
import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="Kalymnos crags – step 2: guidebook crag planner")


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
    crags_geo = json.loads(_read("crags.geojson"))
    gb = pd.read_csv(io.StringIO(_read("guidebook_2025/crags.csv")), dtype={"gb_id": str, "gb_page": "Int64"})
    xw = pd.read_csv(io.StringIO(_read("guidebook_2025/crosswalk.csv")), dtype={"gb_id": str}).fillna("")
    return crags_geo, gb, sources, xw


@app.cell
def _(mo, sources):
    _g, _o = sources["guidebook_2025"], sources["osm"]
    mo.md(f"""
    # Kalymnos climbing map · step 2: the guidebook's crag planner

    The **Crag Planner** and **crag index** of *{_g["label"]}* (book pp. 4–15) were
    transcribed by hand into a table: **99 crags** (61 in the book, 38 "app only"), each with
    its approach, route counts per grade band, exposure, shade hours, best season and how busy
    it gets. The book's descriptions are not copied. The guidebook is the **source of truth**
    (rank 1); Bolt Beta sector names and OpenStreetMap crags are linked to its crag numbers.

    **The guidebook gives no coordinates yet.** Parking coordinates will come next, from
    our own survey. So the shapes on the map below are still OpenStreetMap's
    (<span style="color:{_o['colour']}">■ blue fill</span>), and a
    <span style="color:{_g['colour']}">**magenta outline**</span> marks the ones that now
    carry guidebook information.
    """)
    return


@app.cell
def _(gb, mo, xw):
    _osm = xw[xw.source == "osm"]
    _bb = xw[xw.source == "boltbeta"]
    mo.hstack([
        mo.stat(str(len(gb)), label="guidebook crags", caption=f"{int(gb.in_book.sum())} in book · {int((~gb.in_book).sum())} app only"),
        mo.stat(f"{int(gb.routes_total.sum()):,}", label="routes counted in the planner"),
        mo.stat(f"{gb.gb_id.isin(_osm[_osm.gb_id != ''].gb_id).sum()} / {len(gb)}", label="crags with an OSM shape"),
        mo.stat(f"{(_bb.level != 'unmatched').sum()} / {len(_bb)}", label="Bolt Beta sectors linked"),
        mo.stat(f"{(_osm.level != 'unmatched').sum()} / {len(_osm)}", label="OSM crags linked"),
    ], justify="start", gap=2)
    return


@app.cell
def _(mo):
    mo.md("""
    ## Find a crag
    Filter the guidebook crags by what you need. Shade uses the book's definition (hot
    months, spring and summer). "Spring" = March–May, "Autumn" = September–November.
    """)
    return


@app.cell
def _(mo):
    island = mo.ui.multiselect(["Kalymnos", "Telendos", "Pserimos"], value=["Kalymnos", "Telendos"], label="Island")
    month = mo.ui.dropdown(
        {m: i for i, m in enumerate(["Any", "January", "February", "March", "April", "May", "June", "July",
                                     "August", "September", "October", "November", "December"])},
        value="Any", label="Good in month",
    )
    shade_at = mo.ui.slider(0, 20, value=0, step=1, label="Shaded at (hour, 0 = don't care)", show_value=True)
    max_walk = mo.ui.slider(0, 80, value=80, step=5, label="Max walk (min)", show_value=True)
    band = mo.ui.dropdown(
        {"any": "", "up to 5c+": "routes_upto_5c", "6a–6b+": "routes_6a_6b", "6c–7a+": "routes_6c_7a", "7b and up": "routes_7b_up"},
        value="any", label="Grade band",
    )
    min_routes = mo.ui.slider(0, 40, value=0, step=1, label="…with at least N routes", show_value=True)
    no_boat = mo.ui.checkbox(label="No boat needed")
    mo.vstack([
        mo.hstack([island, month, band, min_routes], justify="start", gap=2),
        mo.hstack([shade_at, max_walk, no_boat], justify="start", gap=2),
    ])
    return band, island, max_walk, min_routes, month, no_boat, shade_at


@app.cell
def _(band, gb, island, max_walk, min_routes, month, no_boat, shade_at):
    def _shaded(r, h):
        if r.shade_all_day:
            return True
        hh = f"{h:02d}:00"
        return (isinstance(r.shade_until, str) and hh < r.shade_until) or (isinstance(r.shade_after, str) and hh >= r.shade_after)

    sel = gb[gb.island.isin(island.value)].copy()
    if month.value:
        sel = sel[sel.season_months.astype(str).apply(lambda s: str(month.value) in s.split(","))]
    if shade_at.value:
        sel = sel[sel.apply(lambda r: _shaded(r, shade_at.value), axis=1)]
    sel = sel[sel.walk_min_low.fillna(0) <= max_walk.value]
    if no_boat.value:
        sel = sel[~sel.boat]
    if band.value and min_routes.value:
        sel = sel[sel[band.value] >= min_routes.value]
    return (sel,)


@app.cell
def _(crags_geo, folium, gb, mo, sel, sources, xw):
    _gbc, _osmc = sources["guidebook_2025"]["colour"], sources["osm"]["colour"]
    _link = xw[(xw.source == "osm") & (xw.gb_id != "")].set_index("source_key")
    _info = gb.set_index("gb_id")
    _keep = set(sel.gb_id)

    _feats = []
    for _f in crags_geo["features"]:
        _k = _f["properties"]["crag_id"]
        if _k not in _link.index:
            continue
        _l = _link.loc[_k]
        if _l.gb_id not in _keep:
            continue
        _r = _info.loc[_l.gb_id]
        _p = {
            "crag": f"{_l.gb_id} {_r['name']}" + (f" / {_l.sub_sector}" if _l.sub_sector else ""),
            "osm_name": _f["properties"]["name"],
            "approach": _r.approach_text,
            "routes": f"{_r.routes_total}  (≤5c+ {_r.routes_upto_5c} · 6a–6b+ {_r.routes_6a_6b} · 6c–7a+ {_r.routes_6c_7a} · 7b+ {_r.routes_7b_up})",
            "exposure": _r.exposure, "shade": _r.shade_text, "season": _r.season_text,
            "busy": "•" * int(_r.busy),
            "page": "app only" if not _r.in_book else f"p. {_r.gb_page}",
        }
        _feats.append({"type": "Feature", "geometry": _f["geometry"], "properties": _p})

    m = folium.Map(location=[36.99, 26.98], zoom_start=12, tiles=None, control_scale=True)
    folium.TileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Imagery © Esri, Maxar, Earthstar Geographics | Shapes © OpenStreetMap contributors (ODbL) | "
             "Crag info: Kalymnos Climbing Guidebook 2025, A. Theodoropoulos",
        name="Satellite",
    ).add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap", show=False).add_to(m)
    folium.TileLayer(
        "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", name="OpenTopoMap (contours)", show=False, max_zoom=17,
        attr="© OpenStreetMap contributors, SRTM | map style © OpenTopoMap (CC-BY-SA)",
    ).add_to(m)
    if _feats:
        folium.GeoJson(
            {"type": "FeatureCollection", "features": _feats},
            name="Crags (shape: OSM · info: guidebook)",
            style_function=lambda f: {"color": _gbc, "weight": 3, "fillColor": _osmc, "fillOpacity": 0.5},
            tooltip=folium.GeoJsonTooltip(
                ["crag", "osm_name", "approach", "routes", "exposure", "shade", "season", "busy", "page"],
                aliases=["Guidebook crag", "OSM shape", "Approach", "Routes", "Exposure", "Shade", "Best season", "Busy", "Guidebook"],
            ),
        ).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    _no_shape = sorted(set(sel.gb_id) - set(_link.gb_id))
    mo.vstack([
        mo.md(f"**{len(sel)} crags match.** {len(_keep) - len(_no_shape)} are on the map. "
              f"{len(_no_shape)} have no shape yet (listed in the table below with `on_map = false`)."),
        mo.iframe(m.get_root().render(), height="620px"),
    ])
    return


@app.cell
def _(mo, sel, xw):
    _on = set(xw[(xw.source == "osm") & (xw.gb_id != "")].gb_id)
    _t = sel.assign(on_map=sel.gb_id.isin(_on))[[
        "gb_id", "name", "island", "on_map", "gb_page", "sub_sectors", "approach_text", "routes_total",
        "routes_upto_5c", "routes_6a_6b", "routes_6c_7a", "routes_7b_up", "exposure", "shade_text",
        "season_text", "busy",
    ]]
    mo.ui.table(_t, page_size=15, selection=None)
    return


@app.cell
def _(mo):
    mo.md("""
    ## Name links still open
    These names from Bolt Beta and OSM could not be tied to a guidebook crag or sub-sector.
    Aris can settle them. The OSM walls listed here lie between School (26), Olympic Wall (28)
    and Iliada (29). Links that were guessed by hand are in `data/reference/guidebook_aliases.csv`
    (with `sure` / `likely` confidence).
    """)
    return


@app.cell
def _(mo, xw):
    mo.ui.table(xw[xw.level == "unmatched"][["source", "source_name"]], selection=None)
    return


@app.cell
def _(mo):
    mo.md("""
    ---
    Crag information © *Kalymnos Climbing Guidebook (revised 2025)*, Aris Theodoropoulos,
    reproduced here for Rebolt Kalymnos. Crag shapes © OpenStreetMap contributors (ODbL).
    Draft, not for navigation. Check transcribed values against the book (book page numbers
    marked `verify` were hard to read).
    """)
    return


if __name__ == "__main__":
    app.run()
