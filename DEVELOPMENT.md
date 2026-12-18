# Development

How the Fire Frequency workflow works inside, and how to compile, run and release it. For what it does and how to use it, see the [README](README.md).

## How it works

```
set_workflow_details, set_gee_connection, set_time_range, set_groupers (by area name)
load_spatial_features_group (file, URL or EarthRanger spatial feature group)
split_groups → for each area:
  ├─ export_fire_geotiff (metric = years_burned) → years_burned_<area>.tif → create_files_single_view
  └─ create_fire_frequency_layer → BitmapLayer with legend
       + create_polygon_layer_pydeck (outline) + set_base_maps
       → draw_map → fit_map_to_data → persist_text → create_map_widget_single_view
merge_widget_views, merge_file_views → gather_dashboard(widgets, files): one map and one GeoTIFF per area, Area filter
```

The burned-area tasks are in ecoscope.platform, `ecoscope/platform/tasks/analysis/_burned_area.py` ([wildlife-dynamics/ecoscope#979](https://github.com/wildlife-dynamics/ecoscope/pull/979)):

- `data_period` cuts the time range to the months the collection covers: since no earlier than the first image, until no later than the end of the newest image's month.
- `years_burned_image`: each monthly `BurnDate` image becomes its year where it burned, then `countDistinctNonNull` counts the distinct years per pixel; never burned = 0.
- Classes are fixed (`YEARS_BURNED_CLASSES`), and their legend labels are built from the edges. Classes the period can't reach are left out of the legend; colours stay with their class.
- The map is an Earth Engine thumbnail (`getThumbURL`, EPSG:3857) embedded in a deck.gl `BitmapLayer`. The GeoTIFF is a separate `getDownloadURL` request, with -9999 and -inf (outside the area) rewritten to NaN.

`fit_map_to_data` comes from `ecoscope-workflows-ext-custom`. The EarthRanger spatial feature group dropdown is resolved by ecoscope-server's `EarthRangerEnumResolver` (the `ecoscope:transform` override in `spec.yaml`), and needs [wildlife-dynamics/ecoscope#980](https://github.com/wildlife-dynamics/ecoscope/pull/980).

The design spec and the release plan are in `docs/superpowers/`.

## Local development

Needs [pixi](https://pixi.sh). The tasks come from the released `ecoscope-platform` (2.45.0 or later) and `ecoscope-workflows-ext-custom` (0.3.1 or later) set in `spec.yaml`. To try unreleased ecoscope changes, set `ECOSCOPE_SRC` to an ecoscope checkout; both scripts put it first on `PYTHONPATH`.

```bash
pixi run compile     # dev/recompile.sh --install
./dev/run.sh         # run with param.yaml
```

`param.yaml` names the Earth Engine connection `ecoscope_poc`; the key comes from the environment:

```bash
export ECOSCOPE_WORKFLOWS__CONNECTIONS__EARTHENGINE__ECOSCOPE_POC__PRIVATE_KEY_FILE=/path/to/key.json
```

Results go to `/tmp/fire-frequency/output`, or `$OUT`. `param.yaml` reads the areas from `sample_data/aois.gpkg`, which is kept out of git: put a GeoPackage there with a `name` column per area.

## Releasing

To move to a newer ecoscope or task library, raise its version in `spec.yaml` `requirements`, recompile, and rerun to check the same files appear.

A release is cut by merging a PR into the `ecoscope-web` branch: `.github/workflows/tag.yml` reads `ecoscope-workflows-fire-frequency-workflow/VERSION.yaml`, tags `vMAJ.MIN.PATCH` and creates the GitHub release (it fails if that tag already exists). For a release, recompile with `./dev/recompile.sh --update` (as the org's recompile action does): it keeps the lock and `VERSION.yaml`, refreshing the lock and bumping the minor version (the major version if the workflow's parameters changed). `pixi run compile` rebuilds from scratch and resets `VERSION.yaml` to 0.0.0. The ecoscope-web team then attaches the release's `environment.tar` and `metadata.json`.

## Checked on real data

Nov 2000 – Dec 2025, against real Earth Engine:

- Mara / Serengeti: up to 25 years burned, 50% of the area never burned.
- Loita Forest: up to 5 years burned, 94% never burned.
- Samburu Reserve (an area with no detected fire): the run finishes, the map shows only the outline, and the GeoTIFF is all 0 inside and NaN outside.
