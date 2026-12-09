# Fire Frequency

An Ecoscope workflow that maps **how often each part of an area burned**: for every 500 m patch of ground, the number of years it burned in a period you choose.

It uses NASA's MODIS burned-area satellite record, which runs from November 2000 to about two months ago. For each area you get a map in the dashboard and a GeoTIFF you can download for QGIS or ArcGIS.

Use it to find the places that burn almost every year and the places that rarely or never burn, and to compare areas or periods on one colour scale.

**Contents:** [Reading the map](#reading-the-map) · [Running it](#running-it) · [The GeoTIFF](#the-geotiff) · [What MODIS can and can't see](#what-modis-can-and-cant-see) · [Common questions](#common-questions)

---

## Reading the map

Each area has its own map, titled **Fire Frequency**. Pick the area with the **Area** filter at the top of the dashboard.

The map is made of 500 m squares called *pixels*. Each pixel is coloured by **the number of years it burned** in the period:

| Legend | The pixel burned in… |
|---|---|
| **1** | 1 year |
| **2–3** | 2 or 3 years |
| **4–6** | 4 to 6 years |
| **7–10** | 7 to 10 years |
| **11–15** | 11 to 15 years |
| **16–20** | 16 to 20 years |
| **21+** | 21 years or more |
| no colour | no year: MODIS saw no burn |

### An example

Take one pixel and a period of 2001 to 2010. MODIS saw it burn four times:

- June 2002
- March 2005
- August 2005
- September 2008

It burned in three different years, 2002, 2005 and 2008, so it scores **3** and is coloured **2–3**. The two burns in 2005 count as one year.

### Things to know

- **It counts years, not fires.** A year counts if the pixel burned at least once in it. In savanna a patch rarely burns twice in one year, so 3 years is nearly always 3 fires.
- **The legend title shows the period,** for example *Years burned, Nov 2000 – Dec 2025*. That period touches 26 calendar years, so 26 is the highest possible score.
- **Colours mean the same on every map.** The classes are fixed, so 21+ is the same colour in every area and every run, and you can compare maps side by side.
- **Short periods show fewer classes.** 2010 – 2015 touches 6 years, so the legend stops at 4–6.

---

## Running it

Open the workflow in Ecoscope and fill in the form from top to bottom. Only the Earth Engine connection, the time range and the region need you; everything else has a default.

1. **Set Workflow Details:** a name for the run, such as `Mara fires 2000–2025`.
2. **Connect to Earth Engine:** your Google Earth Engine connection. The analysis runs there.
3. **Time Range:** the period to count over.
   - **Since** defaults to 1 November 2000, the start of the MODIS record. Earlier dates are moved up to it.
   - **Until** can be any date. Dates past the newest MODIS month are moved back to it, and the legend shows the date used.
4. **Load Region of Interest:** the areas to map. Each area gets its own map. Choose one source:
   - a **file**: a GeoPackage (`.gpkg`) or GeoParquet (`.parquet`) with a `name` column;
   - a **URL** to such a file;
   - an **EarthRanger** site and one of its **Spatial Feature Groups**.

   The area names appear in the Area filter and in the GeoTIFF file names.
5. **Fire Analysis:** leave **Burned Area Dataset** as `MODIS/061/MCD64A1`. **GeoTIFF Pixel Size** (*Advanced*) sets the GeoTIFF's resolution in metres; the default, 500, is MODIS's own.
6. **Map Style:**
   - **Palette:** the colours from the fewest years (first) to the most (last). The default is the original Fire Monitoring notebook's blue → green → yellow → red, and you can edit, add or reorder colours (2 to 7). Presets are also available: Yellow → orange → red, Orange → red, Pink → red and Inferno.
   - **Fire Layer Opacity** (*Advanced*, default 0.9): lower it to see more of the base map.
7. **Base Maps** (*Advanced*): satellite imagery by default.
8. Press **Run**.

---

## The GeoTIFF

Each area's GeoTIFF is in the dashboard's **Files** tab, which lists the file for the area chosen in the Area filter. It is named after the area, for example `years_burned_Mara_Serengeti.tif`.

It holds the exact number of years for every pixel, not the legend classes:

| Value | Means |
|---|---|
| `0` | did not burn in the period |
| `1`, `2`, … | number of years burned |
| no data | outside the area |

Because unburned is a real `0`, averages and "% of the area burned" come out right without any filtering.

The file is in latitude/longitude (EPSG:4326) and clipped to the area. The meaning of its values is also in the band description, which QGIS and ArcGIS show in the layer properties.

---

## What MODIS can and can't see

The workflow uses **MODIS MCD64A1**, NASA's monthly global burned-area product.

- **Pixels are 500 m.** Small fires, and fires that burn only part of a pixel, are often missed. Read "did not burn" as "MODIS saw no burn".
- **Some fires are hidden.** Low-intensity fires under trees, and burns covered by cloud for weeks, can be missed.
- **At most one burn per pixel per month.** This doesn't affect the count of years.
- **The record starts in November 2000** and runs one to two months behind today.

---

## Common questions

**The map shows only the area's outline.**
MODIS saw no burn in that area during the period. This is common in forest and dry areas with little grass. The GeoTIFF is all `0` inside the area. If the satellite background is missing too, wait a few seconds: the map draws once the background has loaded.

**The legend ends earlier than the date I set.**
Your Until date was past the newest MODIS data, so the period stops at the newest MODIS month.

**Why years, not the number of fires?**
That is the method of Han Olff's original script, and MODIS can't count fires exactly anyway, since it records at most one burn per pixel per month.

**One area's GeoTIFF replaced another's.**
File names keep only the letters and numbers of the area name and turn everything else into `_`. "Mara / Serengeti" and "Mara Serengeti" both become `Mara_Serengeti`. Give areas distinct names.

**How do I see how long ago each place last burned?**
Use the sister workflow, [Time Since Fire](https://github.com/wildlife-dynamics/time-since-fire).

---

Based on the "Fire Monitoring" notebook by Han Olff (University of Groningen) and Jake Wall. MODIS data: Giglio, L., Justice, C., Boschetti, L., Roy, D. (2021). *MODIS/Terra+Aqua Burned Area Monthly L3 Global 500m SIN Grid V061.* NASA EOSDIS Land Processes DAAC.

For developers: how the workflow works inside, running it locally, the original script and releasing are in [DEVELOPMENT.md](DEVELOPMENT.md).
