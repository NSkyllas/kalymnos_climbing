# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo", "folium", "pandas"]
# ///
import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="Kalymnos crags – step 1: OpenStreetMap draft")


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

    def load_geojson(rel):
        return json.loads(_read(rel))

    sources = json.loads(_read("sources.json"))
    crags = load_geojson("crags.geojson")
    parking = load_geojson("parking.geojson")
    paths = load_geojson("paths.geojson")
    route_nodes = load_geojson("osm/route_nodes.geojson")
    # OSM car parks that serve no crag: not in the final layer, shown dimmed for reference only
    _kept = {f["properties"]["parking_id"] for f in parking["features"]}
    other_parking = {"type": "FeatureCollection", "features": [
        f for f in load_geojson("osm/parking.geojson")["features"] if f["properties"]["parking_id"] not in _kept]}
    coverage = pd.read_csv(io.StringIO(_read("coverage.csv")))
    return coverage, crags, other_parking, parking, paths, route_nodes, sources


@app.cell
def _(mo):
    mo.md("""
    # Kalymnos climbing map · step 1: what OpenStreetMap already has

    A volunteer map for **Rebolt Kalymnos**: crags (polygons), parking (points) and
    approach paths (lines) for Kalymnos and Telendos.

    Every feature on the map is coloured by the **data source** it came from, and each
    source has a priority rank. Where two sources cover the same crag, the lower rank wins:
    the *Kalymnos Climbing Guidebook (revised 2025)* by Aris Theodoropoulos always wins over
    everything else. At this step only OpenStreetMap has geometry, so everything is a draft.
    """)
    return


@app.cell
def _(crags, mo, parking, paths, sources):
    def _count(fc, key):
        out = {}
        for f in fc["features"]:
            s = f["properties"].get(key)
            out[s] = out.get(s, 0) + 1
        return out

    source_counts = {
        "crags": _count(crags, "geometry_source"),
        "parking": _count(parking, "source"),
        "paths": _count(paths, "source"),
    }

    def _swatch(c, kind):
        if kind == "basemap":
            return "<span style='color:#888'>background</span>"
        return (f"<span style='display:inline-block;width:14px;height:14px;border-radius:3px;"
                f"background:{c};vertical-align:middle'></span>")

    _rows = []
    for _key, _s in sorted(sources.items(), key=lambda kv: (kv[1]["rank"] is None, kv[1]["rank"] or 0)):
        _n = [source_counts[l].get(_key, 0) for l in ("crags", "parking", "paths")]
        if _s["kind"] == "data":
            _used = " · ".join(f"{n} {l}" for n, l in zip(_n, ("crags", "parking", "paths")))
        elif _s["kind"] == "reference":
            _used = "names → sector checklist"
        elif _s["kind"] == "context":
            _used = "background layer (step 4)"
        else:
            _used = "basemap"
        _name = f"<a href='{_s['url']}' target='_blank'>{_s['label']}</a>" if _s["url"] else _s["label"]
        _rows.append(
            f"<tr><td>{_s['rank'] or ''}</td><td>{_swatch(_s['colour'], _s['kind'])}</td><td><b>{_name}</b></td>"
            f"<td>{_s['provides']}</td><td>{_s['status']}</td><td>{_used}</td><td><small>{_s['licence']}</small></td></tr>"
        )
    mo.vstack([
        mo.md("## Data sources"),
        mo.Html(
            "<table style='border-collapse:collapse;font-size:14px;width:100%'>"
            "<thead><tr style='text-align:left;border-bottom:2px solid #ccc;white-space:nowrap'>"
            + "".join(f"<th style='padding:4px 10px 4px 0'>{h}</th>" for h in
                      ("Rank", "Colour", "Source", "Provides", "Status", "On this map", "Licence / credit"))
            + "</tr></thead><tbody>"
            + "".join(_rows).replace("<tr>", "<tr style='border-bottom:1px solid #eee;vertical-align:top'>")
            .replace("<td>", "<td style='padding:4px 10px 4px 0'>")
            + "</tbody></table>"
        ),
    ])
    return (source_counts,)


@app.cell
def _(coverage, mo, parking, paths):
    _bb = coverage[coverage.in_boltbeta]
    mo.hstack(
        [
            mo.stat(f"{int(_bb.has_geometry.sum())} / {len(_bb)}", label="Bolt Beta sectors with a crag shape"),
            mo.stat(f"{int(_bb.has_path.sum())} / {len(_bb)}", label="…with an approach path"),
            mo.stat(str(int((~coverage.in_boltbeta).sum())), label="extra crags (not on Bolt Beta)"),
            mo.stat(str(len(parking["features"])), label="parking spots"),
            mo.stat(str(len(paths["features"])), label="paths"),
        ],
        justify="start",
        gap=2,
    )
    return


@app.cell
def _(crags, mo):
    _names = sorted(f["properties"]["name"] for f in crags["features"])
    focus = mo.ui.dropdown(["(whole island)"] + _names, value="(whole island)", label="Zoom to crag", searchable=True)
    focus
    return (focus,)


@app.cell
def _(crags, focus, folium, mo, other_parking, parking, paths, route_nodes, source_counts, sources):
    def _col(key):
        return sources.get(key, {}).get("colour", "#999999")

    def _label(key):
        return sources.get(key, {}).get("label", key)

    def _by_source(fc, key):
        groups = {}
        for f in fc["features"]:
            groups.setdefault(f["properties"].get(key, "?"), []).append(f)
        return sorted(groups.items(), key=lambda kv: sources.get(kv[0], {}).get("rank") or 99)

    # Credit only sources that actually have features on the map, plus the basemaps.
    _on_map = {k for c in source_counts.values() for k, n in c.items() if n}
    _credits = " | ".join(dict.fromkeys(
        ("Imagery " if k == "esri_imagery" else "Data ") + s["licence"].replace("ODbL 1.0, ", "") + (" (ODbL)" if k == "osm" else "")
        for k, s in sources.items() if k in _on_map or k == "esri_imagery"
    ))
    m = folium.Map(location=[36.99, 26.98], zoom_start=12, tiles=None, control_scale=True)
    folium.TileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr=_credits, name="Satellite",
    ).add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap", show=False).add_to(m)
    folium.TileLayer(
        "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", name="OpenTopoMap (contours)", show=False, max_zoom=17,
        attr="© OpenStreetMap contributors, SRTM | map style © OpenTopoMap (CC-BY-SA)",
    ).add_to(m)

    # Crags: fill = source colour; solid border = real outline, dashed = approximate shape.
    for _src, _feats in _by_source(crags, "geometry_source"):
        _c = _col(_src)
        folium.GeoJson(
            {"type": "FeatureCollection", "features": _feats},
            name=f"<span style='color:{_c}'>■</span> Crags · {_label(_src)}",
            style_function=lambda f, c=_c: {
                "color": c, "fillColor": c, "weight": 2, "fillOpacity": 0.45,
                "dashArray": None if f["properties"].get("geom_method") in (None, "outline") else "4 3",
            },
            tooltip=folium.GeoJsonTooltip(
                ["name", "geometry_source", "sources_all", "geom_method", "island", "matched_by"],
                aliases=["Crag", "Shape from", "All sources", "Shape method", "Island", "Name match"],
            ),
        ).add_to(m)

    # Paths: colour = source; dashed = flagged for checking (too long / suspicious).
    for _src, _feats in _by_source(paths, "source"):
        _c = _col(_src)
        folium.GeoJson(
            {"type": "FeatureCollection", "features": _feats},
            name=f"<span style='color:{_c}'>━</span> Paths · {_label(_src)}",
            style_function=lambda f, c=_c: {
                "color": c, "weight": 3, "opacity": 0.9,
                "dashArray": None if not f["properties"].get("check") else "7 6",
            },
            tooltip=folium.GeoJsonTooltip(
                ["to_crag", "from_parking", "parking_source", "length_m", "footpath_m", "road_m", "book_walk_min", "implied_kmh", "check"],
                aliases=["To crag", "From parking", "Parking from", "Length (m)", "On trails (m)", "On roads (m)", "Guidebook walk (min)", "Implied km/h", "Check"],
            ),
        ).add_to(m)

    # Parking: dot in source colour with white ring.
    for _src, _feats in _by_source(parking, "source"):
        _c = _col(_src)
        folium.GeoJson(
            {"type": "FeatureCollection", "features": _feats},
            name=f"<span style='color:{_c}'>●</span> Parking · {_label(_src)}",
            marker=folium.CircleMarker(radius=6, color="white", weight=2, fill=True, fill_color=_c, fill_opacity=1),
            tooltip=folium.GeoJsonTooltip(
                ["parking_id", "name", "kind", "serves", "serves_inferred", "draft_path_to", "source", "geom_method", "notes"],
                aliases=["Parking", "Crags (guidebook)", "Kind", "Serves (guidebook ids)", "Of which inferred", "Draft paths to",
                         "Source", "Location", "Notes"],
            ),
        ).add_to(m)

    folium.GeoJson(
        other_parking,
        name="<span style='color:#999'>○</span> Other car parks · OSM, serve no crag (not in the inventory)",
        show=False,
        marker=folium.CircleMarker(radius=4, color="#999999", weight=1.5, fill=True, fill_color="#ffffff", fill_opacity=0.5),
        tooltip=folium.GeoJsonTooltip(["parking_id", "source"], aliases=["OSM car park", "Source"]),
    ).add_to(m)

    _c = _col("osm")
    folium.GeoJson(
        route_nodes,
        name=f"<span style='color:{_c}'>·</span> Route start points · {_label('osm')}",
        show=False,
        marker=folium.CircleMarker(radius=2.5, color=_c, weight=0, fill=True, fill_color=_c, fill_opacity=1),
        tooltip=folium.GeoJsonTooltip(["name", "grade"], aliases=["Route", "Grade"]),
    ).add_to(m)

    if focus.value != "(whole island)":
        _f = next(f for f in crags["features"] if f["properties"]["name"] == focus.value)
        m.fit_bounds(folium.GeoJson(_f).get_bounds(), max_zoom=18)

    folium.LayerControl(collapsed=False).add_to(m)

    _legend = "".join(
        f"<span style='white-space:nowrap;margin-right:16px'><span style='display:inline-block;width:12px;height:12px;"
        f"background:{s['colour']};border-radius:2px;margin-right:4px;vertical-align:middle'></span>{s['rank']}. {s['label']}</span>"
        for s in sorted(sources.values(), key=lambda s: s["rank"] or 99) if s["kind"] == "data"
    )
    mo.vstack([
        mo.Html(
            f"<div style='font-size:13px;line-height:1.8'>{_legend}<br>"
            "<span style='color:#666'>Polygons = crags (dashed border = approximate shape) · "
            "lines = approach paths (dashed = flagged, check) · dots = parking. "
            "Turn each source on or off in the map's layer box.</span></div>"
        ),
        mo.iframe(m.get_root().render(), height="660px"),
    ])
    return


@app.cell
def _(mo):
    mo.md("""
    **How the OSM draft was made.** Crag shapes are approximate. When OSM only has a line
    along the cliff foot or the route start points, the crag is a 12 m buffer around them.
    Paths are the shortest walk on OSM trails and roads (roads counted 3× longer), starting
    from the guidebook's parking point for that crag, otherwise from the nearest parking spot along
    the network (see step 3). Parking dots are only spots that serve a crag (all from the
    guidebook so far); other OSM car parks are a separate grey layer, off by default.
    Telendos crags should start from the boat jetty, not from parking.

    ## Sector checklist
    One row per Bolt Beta sector, plus crags that Bolt Beta doesn't list.
    Filter on `has_geometry = false` to see what is still missing; `geometry_source` shows
    which source each shape came from.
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
        if f["properties"].get("matched_by") not in (None, "exact")
    ]
    mo.ui.table(pd.DataFrame(_rows).sort_values(["matched_by", "name"]), page_size=15, selection=None)
    return


@app.cell
def _(mo):
    mo.md("""
    ---
    Draft for [Rebolt Kalymnos](https://reboltkalymnos.org/). Not for navigation.
    Credits for every source are listed in the *Data sources* table above.
    """)
    return


if __name__ == "__main__":
    app.run()
