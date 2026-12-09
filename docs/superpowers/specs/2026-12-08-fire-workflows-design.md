# Fire Frequency and Time Since Fire workflows: design

Date: 2026-12-08
Repos: `wildlife-dynamics/fire-frequency`, `wildlife-dynamics/time-since-fire`, and new tasks in `wildlife-dynamics/ecoscope`.

## Intent

Port the "Fire Monitoring" Colab notebook (Han Olff, University of Groningen; Jake Wall) to two Ecoscope workflows, so
conservation teams can map fire history for their own areas from the Ecoscope app instead of running a notebook.

The request named two outputs, and each becomes its own workflow:

1. **Fire frequency by area**: how many years each place burned in the analysis period. Map plus GeoTIFF.
2. **Time since fire by area**: how long since each place last burned, counted back from the end of the analysis
   period. Places with no fire in the record are shown as "longer than the record". Map plus GeoTIFF.

Both use MODIS monthly burned area (MCD64A1, 500 m, Nov 2000 onwards) from Google Earth Engine.

## Goals

- One form per workflow in the Ecoscope app, with the same shared sections other Earth Engine workflows have
  (connection, time range, region of interest, groupers, base maps).
- Maps comparable between areas and runs: fixed class breaks, not data-driven ones.
- A GeoTIFF per area that a GIS user can analyse directly.
- A dashboard with one map per area, switched by the area filter.

## Non-goals

- Statistics, charts or tables (burned area per year, trends). Possible later; not asked for.
- Fire detection from active-fire products (FIRMS/VIIRS). MCD64A1 burned area only.
- Fire severity or seasonality maps.
- A combined single workflow with both maps.

## Anti-goals

- Maps whose colours mean different things in different areas or runs (data-driven breaks).
- A GeoTIFF where "never burned" and "outside the area" can't be told apart.
- A form so long that the analysis settings get lost among display settings.

## Constraints

- MCD64A1 starts in November 2000 and lags real time by one to two months.
- MCD64A1 (500 m) misses many small or low-intensity fires. "Never burned" means "no burn MODIS could detect".
- Earth Engine service-account access through the platform's named Earth Engine connection.
- Task signatures must compile with wt-compiler 0.8.1 into rjsf the Ecoscope app renders.
- rjsf-overrides can set values at a path but not delete them, so the palette schema is replaced wholesale by override.

## Approaches considered

**Workflow split**
- *One workflow with both maps* (the notebook's shape): one form, one run. Rejected: the request asked for two outputs
  with different settings (the time-since map needs a "not burned" class, the frequency map doesn't), and two
  workflows keep each form short.
- *Two workflows, two repos* (picked): `fire-frequency` and `time-since-fire`, one workflow per repo like the other
  wildlife-dynamics workflows. They share the same task module.

**Where the tasks live**
- *In each workflow repo* as a local task package: fastest to change, but two copies of the same Earth Engine code.
- *ext-custom*: shared, but Earth Engine layer tasks already live in ecoscope core.
- *ecoscope core* (picked): `ecoscope/platform/tasks/analysis/_burned_area.py`, next to the other Earth Engine
  layer tasks (forest change, NDVI). Until released, both workflows run it from a local checkout (see Development).

**Map rendering**
- *Download the raster and colour it locally* (what the ported script does): exact colours, needs the full array.
- *Earth Engine thumbnail* (picked): classify and colour in Earth Engine, fetch a PNG with `getThumbURL` in
  EPSG:3857, return a `BitmapLayerDefinition` with a legend. Same pattern as the platform's other Earth Engine
  layers. The GeoTIFF is a separate download (`getDownloadURL`), so the map and the file don't share a download.

## Design

### Calculations

- **Years burned** (Fire Frequency): for each monthly image in the period, the pixel's calendar year where
  `BurnDate > 0`; count distinct years per pixel (`countDistinctNonNull`). A year counts if the pixel burned in any
  month. Never burned = 0.
- **Years since fire** (Time Since Fire): the latest burn date in the period (year start + `BurnDate - 1` days), then
  `(end of period − last burn) / 365.25 days`. No burn in the period = masked.
- The period comes from the form's time range (`since`, `until`). There is no separate reference date: years since
  fire are counted back from `until`.
- **The period is clamped to the data** (`data_period`, used by all three tasks). MODIS lags real time by one to two
  months, so an `until` past the newest image would make every "years since fire" too old and hide the latest months.
  `until` becomes the end of the newest image's month, `since` no earlier than the first image (Nov 2000). The legend
  names the dates actually used ("Years since fire, to Sep 2026", "No fire since Nov 2000"), so the clamp is visible.
  Periods inside the record are unchanged.

### Classes (fixed)

| Map | Classes |
|---|---|
| Years burned | 1, 2–3, 4–6, 7–10, 11–15, 16–20, 21+ (never burned is transparent) |
| Years since fire | < 1, 1–2, 2–5, 5–10, 10–15, 15–20, 20+, plus "No fire since <Mon YYYY of since>" |

The legend leaves out classes the period can't reach (user's choice, after a 2010–2015 run listed 10–15, 15–20
and 20+ with nothing in them). Years since fire keeps a class if its lower edge is at most the period's length in
years; years burned keeps it if its lower edge is at most the number of calendar years the period touches.
Each class keeps its colour, so maps of different periods still compare.

### Tasks (ecoscope core, `_burned_area.py`)

- `create_fire_frequency_layer(client, aoi, image, time_range, palette, opacity=0.9) -> BitmapLayerDefinition`
- `create_time_since_fire_layer(client, aoi, image, time_range, palette, unburned_color, opacity=0.9) -> BitmapLayerDefinition`
- `export_fire_geotiff(client, aoi, image, time_range, metric, root_path, scale=500) -> str` (path to the GeoTIFF)
- `FirePalette`: `preset` (a preset name or `"custom"`) and `colors` (2–7 hex colours, only for custom). Presets
  are matplotlib colormaps sampled over a fixed slice; custom colours are blended to fill the 7 classes. Layer
  tasks take it with no default (an object-level default stops rjsf filling the custom colour list); each workflow
  sets its default preset by override.
- Unit tests: `tests/platform/tasks/test_burned_area.py` (palette colours, presets, custom blending, validation,
  class labels, rgba, period clamping with Earth Engine mocked). The Earth Engine calls were smoke-tested against real Earth Engine, not unit-tested.

### GeoTIFF

- Float32, EPSG:4326, default 500 m pixels (Advanced: "GeoTIFF Pixel Size"), clipped to the area, one file per area:
  `years_burned_<area>.tif` / `years_since_fire_<area>.tif` in the results folder.
- Outside the area = NaN (the file's no-data value).
- Years burned: never burned = **0**, the true count, so means and "% burned" work without filtering.
- Years since fire: no fire on record = **-1**. There is no true value: 0 would read "burned just now", the record
  length would claim a fire that never happened, and no-data would hide the difference from outside the area. -1 is
  documented in the band description ("Years since fire (-1 = no fire on record, exclude before averaging; NaN =
  outside the area)") and in the workflow metadata. Users must exclude -1 before averaging.

### Forms

Shared sections, in order: Workflow Details, Connect to Earth Engine, Time Range (since defaults to 2000-11-01),
Set Groupers (fixed to Region of Interest), Load Region of Interest (local file, remote URL, or EarthRanger spatial
feature group, with connection and group dropdowns), Fire Analysis, Map Style, Base Maps (default: satellite, World_Imagery at opacity 1).

| Section | Fire Frequency | Time Since Fire |
|---|---|---|
| Fire Analysis | Burned Area Dataset (default `MODIS/061/MCD64A1`); GeoTIFF Pixel Size (Advanced, 500) | same |
| Map Style: Palette | Yellow → orange → red (default), Orange → red, Pink → red, Inferno, Custom colours… | Spectral (default), Red → yellow → blue, Brown → orange → yellow, Inferno, Custom colours… |
| Map Style: other | Fire Layer Opacity (Advanced, 0.9) | Not Burned Colour (Light grey default, or Transparent); Fire Layer Opacity (Advanced, 0.9) |

The palette is one dropdown. Only "Custom colours…" reveals a colour list (2–7 colour pickers, reorderable,
prefilled with the original notebook's blue → green → yellow → red, reversed for Time Since Fire). This uses rjsf
`dependencies` with `oneOf`, set by override on `FirePalette`.

### Map and dashboard

- Layers: base map, fire layer (opacity 0.9), area boundary in plain black, 2 px.
- The view fits the area at the map's real size with `fit_map_to_data` from ext-custom (padding 0.1, fixed).
- Dashboard: one map widget per area ("Fire Frequency" / "Time Since Fire"), area filter from the groupers.

### Development and release

- Both repos: `pixi run compile` (wt-compiler 0.8.1, Python 3.12, ruff < 0.17 in a `compile` environment) and
  `dev/run.sh` (runs `param.yaml`). With `ECOSCOPE_SRC=<ecoscope checkout>`, both put that checkout first on
  `PYTHONPATH`, so task edits need no recompile. Spec changes do.
- Sample data: `sample_data/aois.gpkg` with Mara / Serengeti and Loita Forest. (Samburu Reserve was dropped: MODIS
  shows no burns there.)
- Release order: ecoscope PR with `_burned_area.py` (branch `zak/burned-area-tasks`) → release → raise
  `ecoscope-platform` minimum in both specs and drop `ECOSCOPE_SRC` → recompile both.
- *My call:* the EarthRanger region-source change (`_spatial_features.py`) goes in its own ecoscope PR, since other
  workflows use that module. It is backward compatible: a bare connection name is still accepted.
- *My call:* if published ext-custom lacks `fit_map_to_data`, release ext-custom first and raise its minimum in both
  specs before the workflows are released.
- *My call:* GeoTIFF export uses `getDownloadURL`, written with the platform's `_persist_bytes` (local or cloud
  results folder). An area too large for `getDownloadURL` fails with Earth Engine's error. shortcut: no tiling or
  Drive/Cloud Storage export; add it if a real area hits the limit.

## Decisions and their reasons

- **Palette names**: plain colour runs ("Red → yellow → blue"), or the colormap's own name where it is well known
  ("Inferno", "Spectral"). The user asked for names that make sense.
- **Notebook colours**: not a preset; they are the Custom default, so the original notebook look is one click away.
- **Palette has no object default** in the task: an object-level default stops rjsf filling the revealed colour list.
- **Not Burned Colour defaults to light grey at 40% opacity (`#D9D9D966`)** (user's choice, after comparing Transparent,
  solid light grey and see-through light grey on Mara and Loita): areas with no fire on record are marked, and the
  satellite image still shows through. Transparent is the other option (solid Grey #9E9E9E was dropped). The task accepts any
  `#RRGGBB`, or `#RRGGBBAA` where the last byte sets that colour's opacity.
- **Map padding fixed at 0.1** (user's choice after trying it as a form field): a display detail, not worth a field.
- **No title drawn on the map**; the widget title is fixed in the spec ("Fire Frequency" / "Time Since Fire"), so there
  is no Dashboard section in the form.
- **Map zoom** uses ext-custom `fit_map_to_data` (as in esri-er-feature-sync): draw_map's run-time zoom (7 for Mara)
  was too loose, and only the browser knows the card's real size.
- **EarthRanger as a region source**: `load_spatial_features_group` already supported it; the override hiding it is
  removed. Its data source and group are dropdowns like other workflows: in ecoscope `_spatial_features.py`,
  `EarthRangerSpatialFeatures.data_source` becomes an `EarthRangerConnection` (a bare string is still accepted, so old
  params work) and the group gets an `EarthRangerEnumResolver` `ecoscope:transform` override (type
  `spatial_feature_group`, depends on the chosen data source). ecoscope-server PR #744 resolves this inside anyOf
  variants in `$defs`.
- **Clamp the period to the data and say so in the legend** (user's choice over using the end date as set): values
  stay correct when the end date is past the newest MODIS month, and the legend shows the date used.
- **GeoTIFF -1** for no fire on record (see GeoTIFF above), documented in the file and metadata.

## Status (2026-12-08)

- **Current state: everything above is built, nothing is committed.** `_burned_area.py` and its tests are in the
  ecoscope worktree on branch `zak/burned-area-tasks`; both workflow repos exist with spec, params, layout, metadata,
  compile and run scripts, and compiled packages. The remaining work is to finish, verify, commit and release, not to
  build from scratch.

- Tests: `test_burned_area.py` 20 passing; `test_spatial_features.py` passing with 2 new tests (string or dict data
  source; `$ref` in the schema).
- Full runs 2000–2025 (before the latest spec changes): Fire Frequency, Mara max 25 years burned, mean 4.8; Loita 6%
  burned. Time Since Fire, Mara 50% no fire on record, median 1.5 years; Loita 94% no fire on record.
- Not yet verified: that published ext-custom 0.3.0 contains `fit_map_to_data` (recompile of both workflows running).
- Open suggestions, not decided: drop Set Groupers from the form; move Burned Area Dataset to Advanced.
- Nothing committed.

## Left to the builder

- Test structure beyond the existing unit tests (e.g. mocked Earth Engine tests like the forest-change tests).
- README and user guide wording.
- Exact layout.json sizes.

## Documentation to write later

- What -1 means in the Time Since Fire GeoTIFF, how the map shows the same areas, and how to exclude -1 in QGIS,
  ArcGIS and Python before averaging.
- MODIS limits: 500 m, small fires missed, one-to-two-month lag, record starts Nov 2000.
- How a year counts as burned (any month) and how years since fire are counted back from the end of the period.
- That an end date past the newest MODIS month is moved back to that month, and the legend shows the date used.
