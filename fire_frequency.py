"""Fire monitoring maps from MODIS burned area (MCD64A1), ported to current ecoscope.

Port of the "Fire Monitoring" Colab notebook (Han Olff, Jake Wall). Makes two maps for an AOI:
the number of fires per pixel, and years since the last fire. Each is saved as a GeoTIFF
(for a GIS) and an HTML map.

usage: pixi run fire [--aoi "Mara / Serengeti"] [--datum 2026-12-08] [--scale 500] [--style satellite|light|dark|terrain|all]
"""

import argparse
import datetime as dt
import json
import os
import urllib.request
from pathlib import Path

import ee
import geopandas as gpd
import numpy as np
import rasterio
import matplotlib as mpl
from lonboard._layer import BitmapTileLayer
from PIL import Image

from ecoscope.mapping import EcoMap

HERE = Path(__file__).parent
DAY_MS = 86_400_000
KEY_ENV = "ECOSCOPE_WORKFLOWS__CONNECTIONS__EARTHENGINE__ECOSCOPE_POC__PRIVATE_KEY_FILE"


def init_ee():
    # Same as poc/animate-tracks-extensions/scripts/ee_init.py: the connection's ee_project denies this account.
    key = json.loads(Path(os.environ[KEY_ENV]).read_text())
    ee.Initialize(ee.ServiceAccountCredentials(key["client_email"], key_data=json.dumps(key)))


def fire_images(datum: dt.date):
    """Fire count and years since last fire, from monthly MODIS burn dates before `datum`."""
    datum_ms = ee.Date(datum.isoformat()).millis()
    burn = ee.ImageCollection("MODIS/061/MCD64A1").filterDate("2000-01-01", datum.isoformat()).select("BurnDate")
    last_month = dt.datetime.fromtimestamp(burn.aggregate_max("system:time_start").getInfo() / 1000, dt.UTC)

    # BurnDate is the day of year (1-366); 0 = unburned, negative = unmapped/water.
    count = burn.map(lambda img: img.gt(0)).sum().unmask(0)  # never burned = 0, so GIS means and % burned are right

    def burn_ms(img):
        jan1 = ee.Date.fromYMD(ee.Date(img.get("system:time_start")).get("year"), 1, 1).millis()
        return ee.Image.constant(jan1).add(img.subtract(1).multiply(DAY_MS)).toDouble().updateMask(img.gt(0))

    last_burn = burn.map(burn_ms).max()
    years_since = ee.Image.constant(datum_ms).subtract(last_burn).divide(365.25 * DAY_MS)
    return count, years_since, last_month


def download_tif(img: ee.Image, aoi: gpd.GeoDataFrame, scale: int, path: Path):
    """Download `img` over the AOI as a float GeoTIFF; outside the AOI and masked pixels become NaN."""
    geom = ee.Geometry(aoi.geometry.iloc[0].__geo_interface__)
    url = (
        img.clip(geom)
        .unmask(-9999)
        .toFloat()
        .getDownloadURL({"region": geom.bounds(), "scale": scale, "crs": "EPSG:4326", "format": "GEO_TIFF"})
    )
    with urllib.request.urlopen(url) as r:
        path.write_bytes(r.read())
    with rasterio.open(path, "r+") as ds:
        data = ds.read(1)
        data[(data == -9999) | ~np.isfinite(data)] = np.nan  # EE writes the clipped-away area as -inf
        ds.write(data, 1)
        ds.nodata = np.nan
    return data


# Fixed, meaningful class breaks (comparable between AOIs and runs) instead of equal-width bins.
CLASSES = {
    "count": ([1, 2, 4, 7, 11, 21, 31, np.inf], ["1", "2–3", "4–6", "7–10", "11–20", "21–30", "31+"]),
    "years": ([0, 1, 2, 5, 10, 15, 20, np.inf], ["< 1", "1–2", "2–5", "5–10", "10–15", "15–20", "20+"]),
}
ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
# basemap, labels drawn over the fire layer (None if the basemap has its own), a matplotlib colormap per map
# kind ("_r" reverses it), and the slice of the colormap to use.
STYLES = {
    "light": dict(base=ESRI.format("Canvas/World_Light_Gray_Base"), labels=ESRI.format("Canvas/World_Light_Gray_Reference"),
                  count="YlOrRd", years="RdYlBu", span=(0.08, 0.95)),
    "dark": dict(base=ESRI.format("Canvas/World_Dark_Gray_Base"), labels=ESRI.format("Canvas/World_Dark_Gray_Reference"),
                 count="inferno", years="inferno_r", span=(0.3, 1.0)),
    "satellite": dict(base=ESRI.format("World_Imagery"), labels=ESRI.format("Reference/World_Boundaries_and_Places"),
                      count="YlOrRd", years="Spectral", span=(0.05, 0.95)),
    "terrain": dict(base=ESRI.format("World_Topo_Map"), labels=None,
                    count="OrRd", years="YlOrBr_r", span=(0.15, 1.0)),
}


def classify(data: np.ndarray, edges: list[float], cmap_name: str, span=(0.08, 0.95)) -> tuple[Image.Image, list[str]]:
    """Colour each pixel by class; NaN stays transparent. Returns the RGBA image and the class colours."""
    # span is a slice of the base colormap; "_r" walks that same slice backwards
    xs = np.linspace(*span, len(edges) - 1)
    colors = mpl.colormaps[cmap_name.removesuffix("_r")](xs[::-1] if cmap_name.endswith("_r") else xs)
    idx = np.digitize(data, edges[1:-1])  # class 0..n-1
    rgba = np.round(colors[idx] * 255).astype(np.uint8)  # round like to_hex, so map and legend colours match
    rgba[np.isnan(data) | (data < edges[0])] = 0  # no data, and 0 fires, stay transparent
    rgba = rgba.repeat(4, axis=0).repeat(4, axis=1)  # upsample so the browser keeps pixel edges crisp
    return Image.fromarray(rgba, "RGBA"), [mpl.colors.to_hex(c) for c in colors]


def fit_view(aoi: gpd.GeoDataFrame, width=800, height=700, pad=1.15) -> dict:
    """Center and zoom that fit the AOI in a `width` x `height` px view (deck.gl: the world is 512 px at zoom 0)."""
    minx, miny, maxx, maxy = aoi.total_bounds
    merc = lambda lat: np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))  # noqa: E731
    zx = np.log2(width * 360 / (512 * (maxx - minx) * pad))
    zy = np.log2(height * 2 * np.pi / (512 * (merc(maxy) - merc(miny)) * pad))
    return dict(longitude=(minx + maxx) / 2, latitude=(miny + maxy) / 2, zoom=float(min(zx, zy)), pitch=0, bearing=0)


def make_map(tif: Path, data: np.ndarray, aoi: gpd.GeoDataFrame, kind: str, title: str, legend: str, out: Path, style="satellite"):
    st = STYLES[style]
    edges, labels = CLASSES[kind]
    img, colors = classify(data, edges, st[kind], st["span"])
    with rasterio.open(tif) as ds:
        bounds = np.array(ds.bounds)

    m = EcoMap(static=False)
    m.add_layer(BitmapTileLayer(data=st["base"], tile_size=256, max_zoom=16))
    m.add_layer(EcoMap.pil_layer(img, bounds, opacity=0.9))
    if st["labels"]:
        m.add_layer(BitmapTileLayer(data=st["labels"], tile_size=256, max_zoom=16))
    m.add_layer(EcoMap.polygon_layer(aoi.copy(), filled=False, stroked=True, get_line_color=[0, 0, 0, 255], line_width_min_pixels=2))
    m.add_title(title)
    m.add_legend(title=legend, labels=labels, colors=colors, placement="bottom-right")
    m.add_north_arrow(placement="top-left")
    m.set_view_state(**fit_view(aoi))
    m.to_html(out, title=title)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--aoi", default="Mara / Serengeti", help="name in data/AOIs.gpkg")
    p.add_argument("--datum", type=dt.date.fromisoformat, default=dt.date.today(), help="date to count 'years since' from")
    p.add_argument("--scale", type=int, default=500, help="pixel size in metres (MODIS is 500 m)")
    p.add_argument("--out", type=Path, default=HERE / "outputs")
    p.add_argument("--style", choices=[*STYLES, "all"], default="satellite", help="'all' also writes styles/index.html to compare them")
    a = p.parse_args()

    aoi = gpd.read_file(HERE / "data/AOIs.gpkg", layer="AOIs").to_crs(4326).set_index("name")
    if a.aoi not in aoi.index:
        p.error(f"--aoi must be one of: {', '.join(aoi.index)}")
    aoi = aoi.loc[[a.aoi], ["geometry"]]
    a.out.mkdir(parents=True, exist_ok=True)

    init_ee()
    count, years_since, last_month = fire_images(a.datum)
    period = f"Nov 2000 – {last_month:%b %Y}"  # MCD64A1 starts Nov 2000 and lags a month or two

    maps = [
        (count, "MODIS_Num_Fires", "count", f"{a.aoi}: number of fires", f"Fires, {period}"),
        (years_since, "MODIS_Years_Since_Last_Fire", "years", f"{a.aoi}: years since last fire", f"Years before {a.datum:%d %b %Y}"),
    ]
    for img, name, kind, title, legend in maps:
        tif = a.out / f"{name}.tif"
        data = download_tif(img, aoi, a.scale, tif)
        assert np.isfinite(data).any(), f"{name}: no data inside the AOI"
        print(f"{name}: min {np.nanmin(data):.1f}, max {np.nanmax(data):.1f} -> {tif.name}")
        if a.style != "all":
            make_map(tif, data, aoi, kind, title, legend, a.out / f"{name}.html", a.style)
            continue
        for style in STYLES:
            (a.out / "styles" / style).mkdir(parents=True, exist_ok=True)
            make_map(tif, data, aoi, kind, title, legend, a.out / "styles" / style / f"{name}.html", style)
    if a.style == "all":
        write_comparison(a.out / "styles", [name for _, name, *_ in maps])


def write_comparison(folder: Path, names: list[str]):
    """One page with every style side by side: a row per style, a column per map."""
    rows = "".join(
        f"<h2>{style}</h2><div class=row>" + "".join(f'<iframe src="{style}/{n}.html"></iframe>' for n in names) + "</div>"
        for style in STYLES
    )
    css = "body{font:15px system-ui;margin:16px;background:#f4f4f4}h2{margin:18px 0 6px;text-transform:capitalize}" \
          ".row{display:grid;grid-template-columns:1fr 1fr;gap:10px}iframe{width:100%;height:700px;border:0;border-radius:6px;background:#fff}@media(max-width:1500px){.row{grid-template-columns:1fr}}"
    (folder / "index.html").write_text(f"<!doctype html><title>Fire map styles</title><style>{css}</style><h1>Fire map styles</h1>{rows}")
    print(f"comparison -> {folder / 'index.html'}")


if __name__ == "__main__":
    main()
