# Fire Frequency and Time Since Fire: finish and release plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Take the two fire workflows and their ecoscope tasks from "built, uncommitted" to reviewed PRs, then to released and pinned.

**Architecture:** The burned-area tasks live in ecoscope core (`ecoscope/platform/tasks/analysis/_burned_area.py`). Two workflow repos compile specs against them, running from a local ecoscope checkout (`ECOSCOPE_SRC`) until ecoscope is released. The EarthRanger region-source change ships as a separate ecoscope PR.

**Tech Stack:** Python 3.12, Google Earth Engine (`earthengine-api`), pydantic, wt_registry, wt-compiler 0.8.1, pixi, rjsf, pytest.

**Spec:** `fire-frequency/docs/superpowers/specs/2026-12-08-fire-workflows-design.md`

## Global Constraints

- Branch names `zak/<name>`, never `claude/...`; pick before the first push.
- No Claude attribution anywhere: no `Co-Authored-By: Claude` in commits, no "Generated with Claude Code" or other Claude mention in PRs.
- `ecoscope-platform` minimum stays `>=2.44.0,<3.0.0` until Task 6 raises it to the release containing `_burned_area.py`.
- Compile env: `wt-compiler ==0.8.1`, `python 3.12.*`, `ruff <0.17` (wt-compiler runs `python -m ruff`; conda ruff 0.17 dropped the module).
- Fixed classes: years burned `1, 2–3, 4–6, 7–10, 11–15, 16–20, 21+`; years since fire `< 1, 1–2, 2–5, 5–10, 10–15, 15–20, 20+` plus `No fire since <Mon YYYY>`.
- GeoTIFF: years burned never burned = 0; years since fire no fire on record = -1; outside area = NaN; band descriptions from `_BAND_DESCRIPTIONS`.
- Map padding fixed at `0.1` (`fit_map_to_data` partial); map widget titles "Fire Frequency" / "Time Since Fire"; no title drawn on the map.
- Only one session runs compiles and workflow runs at a time (they share `/tmp/<repo>/output`).
- Paths: ecoscope worktree `/Users/zak/Documents/w-dynamics/ecoscope-burned-area` (branch `zak/burned-area-tasks`); repos `/Users/zak/Documents/w-dynamics/fire-frequency` (branch `zak/fire-frequency-script`) and `/Users/zak/Documents/w-dynamics/fire-monitoring/time-since-fire` (branch `zak/time-since-fire-workflow`).

## Review Focus

- **Not Burned Colour = Transparent (`"none"`)**: the legend must not list "No fire since…"; with Grey it must, as the last entry, named from the clamped `since`. → Task 1 test.
- **End date past the newest MODIS month**: the map legend title must name the clamped month, not the requested one. → Task 1 test.
- **An area with no fires at all** (e.g. Samburu Reserve): the run must finish; the map shows only the boundary; GeoTIFF all 0 (frequency) / all -1 (time since). → Task 4 check.
- **Two areas whose names sanitise to the same file name** (e.g. "Mara / Serengeti" and "Mara Serengeti"): the second GeoTIFF overwrites the first. Accepted for now; documented in the README. → Task 4 README step.
- **Region file without a `name` column**: GeoTIFF named `<metric>_aoi.tif`, one file only. Accepted; the form fixes the name column to `name`. → no test; noted here so a reviewer doesn't flag it.

---

### Task 1: Burned-area tasks ready for review (ecoscope PR A)

**Files:**
- Modify: `ecoscope/platform/tasks/analysis/_burned_area.py` (no behaviour change expected; lint/type fixes only)
- Modify: `ecoscope/platform/tasks/analysis/__init__.py` (exports already added)
- Test: `tests/platform/tasks/test_burned_area.py`

**Interfaces:**
- Produces (used by both workflow specs): `create_fire_frequency_layer(client, aoi, image, time_range, palette, opacity=0.9) -> BitmapLayerDefinition`, `create_time_since_fire_layer(client, aoi, image, time_range, palette, unburned_color="none", opacity=0.9) -> BitmapLayerDefinition`, `export_fire_geotiff(client, aoi, image, time_range, metric, root_path, scale=500) -> str`, `FirePalette(preset, colors=None)`, `data_period(image, time_range) -> TimeRange`.

- [ ] **Step 1: Write the legend tests** (Earth Engine mocked: monkeypatch `_burned_area.data_period` to return a fixed clamped `TimeRange` (since Nov 2000, until 30 Sep 2026), `years_since_fire_image` / `years_burned_image` to return a chain mock, `ee.Image` to a chain mock, and `_thumbnail_layer` to `lambda vis, aoi, opacity, legend: legend`)

```python
def test_time_since_legend_names_the_clamped_end():
    legend = create_time_since_fire_layer(client=None, aoi=aoi, image="X", time_range=asked_to_dec_2026,
                                          palette=FirePalette(preset="Spectral"))
    assert legend.title == "Years since fire, to Sep 2026"

def test_transparent_unburned_has_no_legend_entry():
    legend = create_time_since_fire_layer(..., unburned_color="none")
    assert [v.label for v in legend.values] == ["< 1", "1–2", "2–5", "5–10", "10–15", "15–20", "20+"]

def test_grey_unburned_is_the_last_legend_entry():
    legend = create_time_since_fire_layer(..., unburned_color="#9E9E9E")
    assert legend.values[-1].label == "No fire since Nov 2000"
    assert legend.values[-1].color == "rgba(158, 158, 158, 1)"

def test_frequency_legend_names_the_clamped_period():
    legend = create_fire_frequency_layer(..., palette=FirePalette(preset="YlOrRd"))
    assert legend.title == "Years burned, Nov 2000 – Sep 2026"
```

`aoi` is a one-row GeoDataFrame in EPSG:4326 (any small polygon).

- [ ] **Step 2: Run them**

Run: `cd /Users/zak/Documents/w-dynamics/ecoscope-burned-area && PYTHONPATH=$PWD <ecoscope-platform env python> -m pytest -q tests/platform/tasks/test_burned_area.py`
Expected: 24 passed (20 existing + 4 new). The code already exists, so these should pass first time; if one fails, fix the code, not the test.

- [ ] **Step 3: Lint and type-check like CI**

Run: `pre-commit run --files ecoscope/platform/tasks/analysis/_burned_area.py ecoscope/platform/tasks/analysis/__init__.py tests/platform/tasks/test_burned_area.py`, then `mypy ecoscope/platform/tasks/analysis/_burned_area.py` in an env installed with `.[analysis,trends,mapping,plotting,platform] --group mypy`.
Expected: both clean. Fix what they report.

- [ ] **Step 4: Commit only the burned-area files** (leave `_spatial_features.py` and its test for Task 2)

```bash
git add ecoscope/platform/tasks/analysis/_burned_area.py ecoscope/platform/tasks/analysis/__init__.py tests/platform/tasks/test_burned_area.py
git commit -m "Add burned-area tasks: fire frequency and time since fire layers, GeoTIFF export"
```

- [ ] **Step 5: Push `zak/burned-area-tasks` and open the PR** against `master` in `wildlife-dynamics/ecoscope`. Body: what each task does, the fixed classes, the period clamp, GeoTIFF values (0 / -1 / NaN), how it was checked (unit tests + real Earth Engine runs over 2000–2025 for Mara / Serengeti and Loita Forest).

### Task 2: EarthRanger region source with dropdowns (ecoscope PR B)

**Files:**
- Modify: `ecoscope/platform/tasks/io/_spatial_features.py`
- Test: `tests/platform/tasks/test_spatial_features.py`

**Interfaces:**
- Produces: `EarthRangerSpatialFeatures.data_source: EarthRangerConnection` (a bare string is still accepted) and `spatial_features_group_name` titled "Spatial Feature Group". Both workflow specs' `EarthRangerEnumResolver` override depends on `properties.roi.properties.config.properties.data_source.properties.name`.

- [ ] **Step 1: Create a separate worktree** from `origin/master`: `git worktree add ../ecoscope-er-region-source -b zak/er-region-source-dropdowns origin/master`.
- [ ] **Step 2: Move the change**: `git -C ../ecoscope-burned-area diff -- ecoscope/platform/tasks/io/_spatial_features.py tests/platform/tasks/test_spatial_features.py | git apply` in the new worktree, then `git -C ../ecoscope-burned-area checkout -- ecoscope/platform/tasks/io/_spatial_features.py tests/platform/tasks/test_spatial_features.py`.
- [ ] **Step 3: Run** `pytest -q tests/platform/tasks/test_spatial_features.py` in the new worktree. Expected: all pass, including the string-or-dict `data_source` test and the `$ref` schema test.
- [ ] **Step 4: Lint and type-check** as Task 1 Step 3, on these two files. Expected: clean.
- [ ] **Step 5: Commit** (`git commit -m "EarthRanger region source: connection and spatial feature group dropdowns"`), push, and open the PR. The body names the backward compatibility (bare connection names still validate) and the ecoscope-server PR #744 dependency for resolvers inside anyOf variants.
- [ ] **Step 6: Point both workflows at both changes while the PRs are open.** `ECOSCOPE_SRC` takes one path, so until PR B merges, run the workflows with `PYTHONPATH=<er worktree>:<burned-area worktree>`. Or, simpler, merge PR B's branch locally into a scratch branch for runs. Record which you used in the Task 4 PR body.

### Task 3: Confirm `fit_map_to_data` resolves from published ext-custom

**Files:** none unless it fails.

- [ ] **Step 1: Compile Fire Frequency** with the final spec: `cd fire-frequency && ECOSCOPE_SRC=<ecoscope worktree> ./dev/recompile.sh --install`. Expected: ends with `Compiled workflow to: …/ecoscope-workflows-fire-frequency-workflow`.
- [ ] **Step 2: Check the task resolved**: `grep -rn "fit_map_to_data" fire-frequency/ecoscope-workflows-fire-frequency-workflow/ecoscope_workflows_fire_frequency_workflow/dags/`. Expected: at least one match.
- [ ] **Step 3: If the compile fails because 0.3.0 lacks the task**: stop; release ext-custom from `ecoscope-workflow-task-library` main (it contains `_fit_map_to_data.py`, merged in #243), then set the `ecoscope-workflows-ext-custom` minimum in both specs to that release and recompile.

### Task 4: Fire Frequency workflow verified and committed

**Files:**
- Modify: `fire-frequency/README.md` (workflow usage), `fire-frequency/.gitignore`
- Commit: `spec.yaml`, `param.yaml`, `layout.json`, `metadata.yaml`, `pixi.toml`, `pixi.lock`, `dev/`, `sample_data/aois.gpkg`, `docs/`, the compiled `ecoscope-workflows-fire-frequency-workflow/` (as wt-hansen-deforestation does), and the existing script files.

**Interfaces:**
- Consumes: Task 1 tasks via `ECOSCOPE_SRC`; Task 3 compiled package.

- [ ] **Step 1: Run** `ECOSCOPE_SRC=<ecoscope worktree> ./dev/run.sh` (with the Earth Engine service account env set). Expected: exit 0; `/tmp/fire-frequency/output` has one `*_map.html` per area, `years_burned_Mara_Serengeti.tif`, `years_burned_Loita_Forest.tif`, `result.json`.
- [ ] **Step 2: Check the outputs**
  - Each GeoTIFF band description is exactly `Years burned (0 = never burned; NaN = outside the area)`.
  - Mara max years burned is 25 (±1 for the clamp).
  - Open each map: the view fits the area with padding, the boundary is black and 2 px, the legend title is `Years burned, Nov 2000 – Dec 2025`, and the base map is satellite.
- [ ] **Step 3: No-fire area check (Review Focus).** Run once with a params copy whose ROI is Samburu Reserve from `data/AOIs.gpkg`. Expected: exit 0, the map shows only the boundary, and the GeoTIFF is all 0 inside and NaN outside. Don't commit that params copy.
- [ ] **Step 4: Check the compiled form.** Load `rjsf.json` in an rjsf preview and confirm:
  - The palette is one dropdown (YlOrRd default, plus "Custom colours…"), and Custom reveals 4 prefilled colour pickers.
  - The Base Maps default is World_Imagery at opacity 1.
  - Load Region of Interest offers Local, Remote and EarthRanger.
  - There is no Dashboard or Map Padding field.
- [ ] **Step 5: README.** Add a "Workflow" section covering:
  - compile (`pixi run compile`) and run (`dev/run.sh`, `ECOSCOPE_SRC`)
  - the outputs
  - the GeoTIFF values
  - that areas whose names sanitise to the same file name overwrite each other's GeoTIFF
  - the MODIS limits from the metadata note
- [ ] **Step 6: Commit and PR.** `.gitignore` excludes `.pixi/`, `outputs/`, `__pycache__/`. Commit with message "Fire Frequency workflow". Push `zak/fire-frequency-script` and open a PR. The body states it needs ecoscope PR A (and PR B for the EarthRanger source) before release.

### Task 5: Time Since Fire workflow verified and committed

Same as Task 4, in `fire-monitoring/time-since-fire`, with these differences:
- [ ] **Step 1: Run.** Expected outputs: `years_since_fire_Mara_Serengeti.tif`, `years_since_fire_Loita_Forest.tif`.
- [ ] **Step 2: Check.**
  - Band description is exactly `Years since fire (-1 = no fire on record, exclude before averaging; NaN = outside the area)`.
  - Loita has about 94% -1; Mara has about 50% -1, with a median around 1.5 among burned pixels.
  - The legend title is `Years since fire, to Dec 2025`. With the default light grey (`#D9D9D966`) the last entry is "No fire since Nov 2000" at 40% opacity; with Transparent there is none; set `unburned_color: "#9E9E9E"` in a params copy once and check the grey "No fire since Nov 2000" entry.
- [ ] **Step 3: Clamp check.** Run once with a params copy where `until` is today's date. Expected: the legend says `to <newest MODIS month>` (e.g. `Sep 2026`), not today's month.
- [ ] **Step 4: Form.** Spectral is the default palette, and Custom prefills the reversed notebook colours. Not Burned Colour offers Light grey (default) or Transparent.
- [ ] **Step 5: README and commit.** Write a README covering what it does, the -1 meaning and how to exclude it, compile and run. Commit "Time Since Fire workflow", push `zak/time-since-fire-workflow`, and open a PR.

### Task 6: After the ecoscope release

- [ ] **Step 1:** In both specs, set `ecoscope-platform` to `">=<release with _burned_area.py>,<3.0.0"` and delete the `ECOSCOPE_SRC` comment in `requirements`.
- [ ] **Step 2:** Recompile both without `ECOSCOPE_SRC`. Expected: both compile. Rerun both and check that the same files appear as in Tasks 4–5.
- [ ] **Step 3:** Commit "Pin released ecoscope-platform" in each repo and push to the open PRs.
