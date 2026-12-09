# fire-frequency

Fire frequency and time since last fire for an area of interest, from MODIS burned area
([MCD64A1](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD64A1), 500 m, monthly, Nov 2000 onwards),
computed in Google Earth Engine and mapped with [ecoscope](https://github.com/wildlife-dynamics/ecoscope).

Ported from the "Fire Monitoring" Colab notebook by Han Olff (University of Groningen) and Jake Wall.

## Outputs

For the chosen AOI, in `outputs/`:

| File | What |
|---|---|
| `MODIS_Num_Fires.tif` | Number of months with a burn per pixel. Never burned = 0, outside the AOI = no data. |
| `MODIS_Years_Since_Last_Fire.tif` | Years between the last burn and `--datum`. Never burned or outside the AOI = no data. |
| `MODIS_Num_Fires.html`, `MODIS_Years_Since_Last_Fire.html` | Interactive maps of the two rasters. Open them in a browser. |

## Run it

Needs [pixi](https://pixi.sh) and an Earth Engine service-account key, given as an ecoscope named connection:

```bash
export ECOSCOPE_WORKFLOWS__CONNECTIONS__EARTHENGINE__ECOSCOPE_POC__PRIVATE_KEY_FILE=/path/to/key.json
```

```bash
pixi run fire
```

Options:

- `--aoi NAME`: an area in `data/AOIs.gpkg` (default `Mara / Serengeti`). Others: Rift / Mosiro, Marmanet Forest, Mau Forest, Loita Forest, Samburu Reserve, Nyakweri.
- `--datum YYYY-MM-DD`: the date "years since last fire" counts from (default today).
- `--scale METRES`: pixel size of the GeoTIFFs (default 500, MODIS's native resolution).
- `--style satellite|light|dark|terrain`: map basemap and colours (default `satellite`). `all` renders every style into `outputs/styles/` with a comparison page.

Check the map class breaks:

```bash
pixi run test
```

## Notes

- Fire count uses fixed classes (1, 2–3, 4–6, 7–10, 11–20, 21–30, 31+) and years since last fire uses (< 1, 1–2, 2–5, 5–10, 10–15, 15–20, 20+), so maps are comparable between AOIs and runs.
- MCD64A1 lags real time by a month or two; the fire-count legend shows the actual period covered.
- The maps embed the rasters, so they keep working offline apart from basemap tiles (Esri, no key needed).

## Workflow

`spec.yaml` is the Fire Frequency Ecoscope workflow: the number of calendar years each 500 m pixel burned in the chosen period, per area. The script above stays as the reference port.

Compile (needs pixi; set `ECOSCOPE_SRC` to a local ecoscope checkout until the burned-area tasks are released):

```bash
ECOSCOPE_SRC=/path/to/ecoscope pixi run compile
```

Run it with `param.yaml` (Earth Engine connection env as above). Results go to `/tmp/fire-frequency/output`, or `$OUT`:

```bash
ECOSCOPE_SRC=/path/to/ecoscope ./dev/run.sh
```

Outputs, one set per area:

| File | What |
|---|---|
| `*_map.html` | Map of years burned, in fixed classes (1, 2–3, 4–6, 7–10, 11–15, 16–20, 21+). Classes the period is too short to reach are left out of the legend. |
| `years_burned_<area>.tif` | Years burned per pixel: `0` = never burned, `NaN` = outside the area. |
| `result.json` | Dashboard description. |

Reading the map:

- A pixel is a 500 m square.
- Each class counts **years**, not fires: "1" = burned in 1 year of the period, "2–3" = burned in 2 or 3 different years, and so on.
- Several burns in the same year count as 1 year (5 burns in 2005 = 1). MODIS records at most one burn per pixel per month.
- The most possible is the number of calendar years the period touches (26 for Nov 2000 – Dec 2025), so "21+" means it burned almost every year.
- No colour = no burn MODIS could detect; small fires can be missed.

Notes:

- The period is clamped to the MODIS record: from Nov 2000 to the newest image's month (MODIS lags a month or two). The legend shows the period actually used.
- MODIS 500 m misses many small or low-intensity fires, so "never burned" means "no burn MODIS could detect".
- GeoTIFF names come from the area name with unsafe characters replaced, so two areas such as "Mara / Serengeti" and "Mara Serengeti" write the same file and the second overwrites the first.
