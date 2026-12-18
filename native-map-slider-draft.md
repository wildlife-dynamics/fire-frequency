# Draft: the fire time slider on ecoscope-web's native map

Status: draft for us to go through. Nothing is pushed, published or sent. The fire workflows stay on the HTML map for now.

## The problem

Alex has moved about 10 workflows (Hansen deforestation among them) to ecoscope-web's native map (`map_v2`). There, `draw_map(output_type="json")` gives a deck.gl JSON spec, and ecoscope-web draws the map itself.

The fire time slider can't run on that map as it's built today. `add_fire_time_slider` pastes two `<script>` blocks into the HTML page (`const D = ...` with the slider's data, then `fire_time_slider.js`). A native map has no page, only JSON, and ecoscope-web doesn't run scripts from workflow output.

## The idea

Build the slider the way the legend and north arrow are built. They're widgets in a shared library, `@ecoscope/ecoscope-deckgl-extensions`, and the JSON names them by type (`"@@type": "LegendWidget"`). The slider becomes one more widget, `FireTimeSliderWidget`, and `add_fire_time_slider` adds this to the map's `widgets` instead of the scripts:

```json
{"@@type": "FireTimeSliderWidget", "id": "fire-time-slider", ...the slider's data}
```

The same slider code then serves both the HTML map and the native map.

## What the preview showed (18 Dec 2026)

**How it was run.** `native-preview.html` draws the map the way ecoscope-web does (its `DeckglRuntimeProvider.tsx`, `EcoscopeDeckglExtensionsRegistrar.tsx` and `DeckglMapWidget.tsx`):

- the same CDN files with the same integrity hashes: mapbox-gl 1.13, the wildlife-dynamics `deck-jupyter-9.4.2-selective.js` runtime, and the CSS;
- the extensions registered through a throwaway deck, then `window.createDeck({container, jsonInput, ...})`;
- no other script on the page.

The one difference from ecoscope-web: the extensions bundle is a local build with the widget, instead of 0.1.1 from jsDelivr.

**The maps used.** Real workflow runs from 18 Dec: Fire Frequency and Time Since Fire for Mara / Serengeti (Nov 2000 – Dec 2025), and Time Since Fire for Samburu (no fires, so everything is the grey "No fire since" class). For each, the map JSON is the page's `jsonInput` plus the slider widget with that page's slider data. That JSON is the same as `draw_map(output_type="json")` gives: both are `pydeck.Deck.to_json()` (checked in ecoscope 2.52.0).

**Results** (`native_check.py`, all three maps pass):

- **Same pictures:** at Dec 2025, Jul 2016, Jan 2010, Mar 2003 and Nov 2000, the native picture equals today's HTML slider in every RGBA value, and the legend title and rows are the same. At Dec 2025 it also equals the workflow's own map and legend.
- **Legend:** across all 302 months, the legend lists exactly the colours drawn.
- **Dark/light switch:** when the app swaps in the spec's own fire layer (as ecoscope-web's dark/light switch does), the slider keeps its month.
- **Hidden:** hiding the slider gives the same screen as the map without it, pixel for pixel, with the workflow's own legend.
- **Errors:** none. Also looked at in the Claude app's browser pane.

## What would change

| Where | Change | Size |
|---|---|---|
| ecoscope-deckgl-extensions (Alex) | Add `FireTimeSliderWidget`; let `LegendWidget` redraw itself so the slider can update it | about 450 lines; bundle 288 → 309 KB (88 → 95 KB gzipped) |
| ecoscope `add_fire_time_slider` | Accept the JSON spec; add a widget entry instead of the scripts; bump `PYDECK_CUSTOM_LIBRARIES` (today 0.1.0) | about 15 lines plus tests |
| ext-custom `fit_map_to_data` | Only takes HTML. Drop it on native maps, as Hansen does, or make a small "fit to data" widget | to decide |
| Fire workflows | `output_type: "json"` and `create_map_v2_widget_single_view`, like Hansen's PR #17 | small spec change, recompile |
| ecoscope-web (Ray) | Pin the new extensions version (today 0.1.1, with its integrity hash) | one line |

Order: release the extensions, then ecoscope, then ecoscope-web's pin, then the workflows.

### ecoscope-deckgl-extensions in detail

- **New `FireTimeSliderWidget`** (`src/widgets/fire-time-slider.ts` and `.css`). It is `fire_time_slider.js` with these changes:
  - its data comes from the widget's props instead of `D`;
  - it gets the deck from `onAdd({deck})` instead of `deckInstance`;
  - it finds the fire layer as the deck's one `BitmapLayer`;
  - its first paint is driven by `onRedraw` instead of polling.
- **`LegendWidget`** draws in `onRenderHTML` instead of `onAdd`, so `setProps({legendValues})` redraws it. The slider sets the fire segment's title and rows that way, so it no longer edits the legend's page elements or copies rows.
- **Behaviour that differs from the HTML slider:**
  - arrow keys step months only while the slider has focus, because a dashboard can show several maps;
  - if the app replaces the fire layer, the slider puts its month back;
  - hiding the slider puts back the layer the app last set;
  - its CSS is scoped under `.fire-time-slider`.
- **deck 9.4 quirk:** deck adds the widget twice (it does the same to `TooltipWidget`; both use `placement: "fill"`). `onAdd` returns the same element the second time.

### ecoscope `add_fire_time_slider` in detail

Take a `DeckJsonSpec` as well as HTML. For a spec:

- read the fire picture from the `BitmapLayer`'s `image`, instead of a regex on the page;
- append the widget entry to `widgets`, instead of the two `<script>` blocks.

`fire_time_slider.js` stays for HTML maps until they are gone. This needs the extensions release that has the widget.

### ext-custom `fit_map_to_data` in detail

It adds a script before `createDeck`, so it can't change a spec. Two options:

- leave the native map alone: Hansen deforestation's native maps don't use it;
- the same fit as a small `FitBoundsWidget` in the extensions, with bounds, padding and max zoom as props. Not built.

### Size

The map JSON grows by the slider's data, which goes inline in the widget entry:

| Map | Without the slider | With it |
|---|---|---|
| Fire Frequency, Mara | 0.43 MB | 0.73 MB (+0.30 MB) |
| Time Since Fire, Mara | 0.40 MB | 1.54 MB (+1.14 MB, one picture per month) |
| Time Since Fire, Samburu | | +0.26 MB |

That is the same amount the HTML page carries today.

## Who needs to agree, and why

On the native map, ecoscope-web can only draw things that are in the shared library ecoscope-deckgl-extensions. So the slider code has to go into that library, which then needs a new release, and ecoscope-web has to move to that release. We can write the code, but we can't merge or release it into their library ourselves.

- **Alex (atmorling):** wrote almost all of ecoscope-deckgl-extensions (39 of its 40 changes) and makes its releases. He also moved the other workflows to the native map.
- **Ray (enlivn):** made the other change to the library and works on ecoscope-web, which would need to load the new version.

Until they agree, the fire workflows stay on the HTML map, which works today.

## Questions for Alex and Ray

1. **Data size:** is a widget with about 0.3–1.2 MB of props (base64 PNG pictures) fine inline, or should big data go out as files, like the parquet URLs for GeoArrow layers?
2. **Legend change:** is it OK for `LegendWidget` to draw in `onRenderHTML`? ecoscope-web's language updater re-reads legend text it hasn't seen, so it should cope, but it remembers the original text per page element.
3. **Layer swaps:** the dark/light switch rebuilds the layers from the spec it saw at the start. The widget copes, but would they rather offer a hook (an event, or `onLayersChange`) than have the slider watch the layers in `onRedraw`?
4. **Fit to data:** who should fit the view to the data on native maps: ecoscope-web, or a widget?
5. **Desktop:** do native maps work in Ecoscope Desktop? ecoscope-web shows "Deck.gl widgets are currently not supported on Ecoscope Desktop" for `map_v2`, but ecoscope-web#1446 (Aug 2026) says Desktop got deck.gl support.
6. **Release:** OK to do a new extensions version, then bump `PYDECK_CUSTOM_LIBRARIES` (0.1.0) in ecoscope and the pinned 0.1.1 and its integrity hash in ecoscope-web?

## Picking this up later

Everything is in the time-slider-poc folder (`/Users/zak/Documents/w-dynamics/time-slider-poc`, not a git repo):

- **The widget code:** `native/ecoscope-deckgl-extensions-fire-time-slider.patch`, one commit on ecoscope-deckgl-extensions v0.1.1 (`d48b9a7`). Apply it to a fresh clone of wildlife-dynamics/ecoscope-deckgl-extensions; nothing is pushed.
- **The built bundle:** `native/ecoscope-deckgl-extensions.js`.
- **The map JSON:** `native/ff-spec.json`, `native/tsf-spec.json` and `native/tsf-samburu-spec.json`, made from real workflow maps by `build_native_spec.py <*_map.html> <out.json>`.
- **The preview page:** `native-preview.html`, served on http://localhost:8769 (`.claude/launch.json` in that folder). Add `?spec=tsf` or `?spec=tsf-samburu` for the others. Screenshot: `native/screenshot-ff-nov2020.jpg`.
- **The check:** `native_check.py <ff|tsf|tsf-samburu> <the *_map.html the spec came from>`.
- **The session that built it:** "Native map time slider preview (deck.gl widget)".

Steps once Alex and Ray agree:
1. PR the widget to ecoscope-deckgl-extensions; Alex releases it.
2. Change `add_fire_time_slider` in ecoscope to add the widget to the map JSON, plus tests; bump `PYDECK_CUSTOM_LIBRARIES`; release ecoscope.
3. Ray moves ecoscope-web to the new extensions version.
4. Switch both fire workflows to `output_type: "json"` and `create_map_v2_widget_single_view`; drop or replace `fit_map_to_data`; recompile.

## Not tested yet

- Inside real ecoscope-web (there was no login or local app): not its React wrapper, its language updater, Studio's shared map, or real dark mode (the theme switch was imitated). Studio gives widgets a scoped deck with `props.layers` and `setProps`, which is all the widget uses, but its legend lookup relies on `widgetManager.getWidgets()`; not run.
- Ecoscope Desktop (see question 5).
- Burned area by month (`burned_by_month`): ported, but there was no run to compare against.
- Safari, Firefox and phones.
- The slider's panel stays light in dark mode.
