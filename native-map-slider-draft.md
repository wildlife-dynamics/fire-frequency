# Draft: the fire time slider on ecoscope-web's native map

Status: draft for us to go through. Nothing is pushed, published or sent. The fire workflows stay on the HTML map for now.

## The problem

Alex has moved about 10 workflows (Hansen deforestation among them) to ecoscope-web's native map (`map_v2`). There, `draw_map(output_type="json")` gives a deck.gl JSON spec, and ecoscope-web draws the map itself.

The fire time slider can't run on that map as it's built today. `add_fire_time_slider` pastes two `<script>` blocks into the HTML page. A native map has no page, only JSON, and ecoscope-web doesn't run scripts from workflow output.

## The idea

Build the slider the way the legend and north arrow are built. They're widgets in a shared library, `@ecoscope/ecoscope-deckgl-extensions`, and the JSON names them by type (`"@@type": "LegendWidget"`). The slider becomes one more widget, `FireTimeSliderWidget`, and `add_fire_time_slider` adds `{"@@type": "FireTimeSliderWidget", ...data}` to the map's widgets instead of scripts. The same slider then works on both the HTML map and the native map.

## What the preview showed (18 Dec 2026)

- **No page scripts:** the slider ran from a JSON spec alone, drawn the way ecoscope-web draws `map_v2`. Same runtime files and the same integrity hashes; only the extensions bundle was a local build.
- **Same pictures:** on three real maps (Fire Frequency Mara, Time Since Fire Mara, Time Since Fire Samburu), the pictures equal today's HTML slider pixel for pixel at Dec 2025, Jul 2016, Jan 2010, Mar 2003 and Nov 2000.
- **Legend:** across all 302 months, the legend rows were exactly the colours drawn.
- **Hidden:** hiding the slider gives the same screen as the map without it.
- **Errors:** none.

Files (in the time-slider-poc folder, not in this repo): `native-preview.html`, `native_check.py`, `build_native_spec.py`, and the widget code as `native/ecoscope-deckgl-extensions-fire-time-slider.patch`. Its README's "Native map preview" section has the details.

## What would change

| Where | Change | Size |
|---|---|---|
| ecoscope-deckgl-extensions (Alex's team) | Add `FireTimeSliderWidget`; let `LegendWidget` redraw itself so the slider can update it | about 450 lines; bundle 88 → 95 KB gzipped |
| ecoscope `add_fire_time_slider` | Accept the JSON spec; add a widget entry instead of the scripts | about 15 lines plus tests |
| ext-custom `fit_map_to_data` | Only takes HTML. Drop it on native maps, as Hansen does, or make a small "fit to data" widget | to decide |
| Fire workflows | `output_type: "json"` and `create_map_v2_widget_single_view`, like Hansen's PR #17 | small spec change, recompile |
| ecoscope-web | Pin the new extensions version (today 0.1.1, with its integrity hash) | one line |

Order: release the extensions, then ecoscope, then ecoscope-web's pin, then the workflows.

## Questions for Alex / the ecoscope-web team

1. **Data size:** the slider's data goes inline in the map JSON: +0.3 MB for Fire Frequency, +1.1 MB for Time Since Fire (one picture per month). Is that OK, or should it go out as files?
2. **Legend change:** is the `LegendWidget` change acceptable?
3. **Layer swaps:** would they rather offer a hook when the app swaps layers (e.g. the dark/light switch) than have the slider watch for it?
4. **Fit to data:** who should fit the view to the data on native maps: ecoscope-web, or a widget?
5. **Desktop:** do native maps work in Ecoscope Desktop? ecoscope-web#1446 (Aug 2026) says desktop got deck.gl support, but its older design notes say `map_v2` isn't supported there.

## Not tested yet

- Inside real ecoscope-web (its React wrapper, language switch, Studio's shared map, real dark mode) and in Ecoscope Desktop.
- The burned-area-by-month version: there was no run to compare against.
- Safari, Firefox and phones.
