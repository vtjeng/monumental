# An Atlas of Monuments

[Contents](https://monumental.vtjeng.com/) · [India](https://monumental.vtjeng.com/india/) · [Indonesia](https://monumental.vtjeng.com/indonesia/)

Each volume pairs fifty monuments with a map inspired by a different cartographic tradition. AI generated the rankings and descriptions. Each entry links to further reading.

[![Two map details from the atlas](series/social-card.png)](https://monumental.vtjeng.com/)

You can search the index and read entries while the map loads. Drag the grip between the index and map sideways on a wide screen or vertically on a phone. Press Escape during a drag to undo it. With the grip focused, use the arrow keys to resize. Double-click, double-tap or press Enter to restore the original split. The tab remembers a separate proportion for each layout across both volumes.

## Run the collection

Run `npm run build` and `python3 -m http.server 8000 --directory public`, then open <http://localhost:8000/>. No API key is needed.

The contents page lives in `series/`. The original India atlas remains independently runnable in `dist/`. The build places it at `/india/` and stages `indonesia/` at `/indonesia/`. Both volumes share the reader, typography, image viewer, touch navigation, search, link handling and filters from `dist/`. The allowlist in `tools/stage.mjs` keeps the data and map renderer specific to each country. A new volume needs its own entry page, map, site records, credited plates, social card and build entry. Add it to the contents page and test its links before publishing.

Run `npm test` for the data and layout checks. After installing the Python requirements and Chromium, run `python tools/volumes.py` for the staged navigation, all 50 Indonesian pins across the map views at eleven sizes, resizing, wheel and touch gestures, label stability, fades, river ink across 13 Indian and nine Java and Bali views, close-up density, chart lettering, image viewer, keyboard, filters and clipboard checks. Use `--refresh` to regenerate the map details and social images with ImageMagick. The optional `CHROMIUM` variable selects a local executable.

### Benchmark loading and resizing

After installing the [Python requirements](tools/requirements.txt) and Chromium, run the [benchmark](tools/benchmark.py) from the checkout root.

```sh
npm run build
python tools/benchmark.py --runs 3 --json test-results/benchmark.json
```

To compare two builds, add `--compare /path/to/other/public`. Each directory must contain both staged volumes. The script alternates the order of the builds, opens a fresh browser context for each run and drags the divider in 20 steps with a mouse or emulated touch. Run on the same idle machine. Local serving leaves out internet latency.

The table reports medians in milliseconds. Index and map mark the first frame callbacks that see each pane ready. Load gap is the longest interval between callbacks before the drag. Drag p95 is the 95th percentile during the drag. Live counts runs where the pane changed size before release.

After release, layout measures when the map dimensions settle and detail measures when the renderer marks the drawing complete. Paint uses Chromium’s next presentation time for the release event. Chromium can omit short events, so the table counts reported events under Seen and uses a dash for missing data. The JSON includes each run’s frame times.

## Drawing the maps

### Sources and drawing tools

- **Identify the sources.** Name the historical map that guides the drawing and the datasets that supply borders, names and locations. Compare whole sheets side by side, then inspect the same stretch of coast on both.
- **Give each drawing tool its own layer.** The pen and brush follow the same coast. Pen pressure changes the width of the ink line. The brush can miss the line, run dry or spread farther inland. Vary these strokes independently.
- **Check the layers alone and together.** [Hide the ink or wash](https://monumental.vtjeng.com/indonesia/pen#pen). Adjusting the hidden layer must leave the visible one unchanged. On a straight shore, [check that the two strokes don’t widen and narrow together](tests/shoreline.cjs).
- **Keep ruled lines straight and stamped letters intact.** On the [atlas stamp](dist/mark.svg), wear leaves gaps in the ink around the rim. Keep paper stains faint enough to read the finest lines.
- **Explain colour differences.** If similar features have different colours, say what distinguishes them. Never invent soundings, flags or boundaries to fill space.

### Labels and zoom

- **Size names by importance to the atlas.** Use colour to distinguish feature types. Sanchi gets the lettering and placement priority of a larger town because it draws pilgrims.
- **Fit names to geography.** Keep state names inside their borders. Try positions clear of coasts and boundaries. Set open-water names along lines of latitude. Align river and strait names with their channels.
- **Leave room for peaks.** Exaggerate relative heights up to a maximum symbol size. Reserve space for every silhouette, even those that appear later, before placing captions.
- **Keep the index usable while the map draws.** Try searching, opening an entry and dragging the divider with the map data still loading. Move the map, pins and legend together.
- **Keep the map frame at the edges.** As the pane gets shorter, reveal more geography or paper at the sides. Compare the last frame of the drag with the first one after release. The scale and centre should match.
- **Keep the reader’s place.** Use one map with shortcuts to selected places. Zoom around the pointer. Test taps near the edges of adjacent pins. Keep the map still while paging through notes and restore the reader’s position in the index.
- **Zoom slowly in both directions.** Anchor pins, names, compass lines and speckles to the map. Return to the same view and check positions and opacity. Compare a crowded coast and a sparse interior at the same scale.
- **Inspect borders at maximum zoom.** Use finer source detail to preserve bends, junctions and genuinely straight boundaries. Check wide and tall views for survey edges that look like borders.

### Rivers

- **Trace each river downstream.** Keep minor tributaries fine. The receiving river must appear at least as early and be at least as thick as either branch. If a river reaches the sea at full detail, show its whole route from its first appearance, through reservoirs and broad channels.
- **Verify gaps before joining them.** Check flow direction against a second source. Nearby streams can drain into different basins. Preserve real inland endings.
- **Stagger rivers of equal width.** Fade in each course as a unit across changes of name. At fixed locations, measure how much rivers darken a white background. Check for jumps between nearby zoom levels and repeat on the way back. See the [India](tools/india_river_density.js) and [Indonesia](tools/river_density.js) tests.

Both volumes use [HydroRIVERS v1.0](https://www.hydrosheds.org/products/hydrorivers) (HydroSHEDS, [Lehner & Grill, 2013](https://doi.org/10.1002/hyp.9740)) to check connections. [India’s generator](tools/linework.py) uses the HydroRIVERS junction for the Bhima and Krishna and retains local river courses in Punjab. [Indonesia’s generator](tools/archipelago.py) records two inferred links in West Java.

## Volume II · Monumental Indonesia

[Visit Borobudur](https://monumental.vtjeng.com/indonesia/#borobudur) · [Social card](indonesia/social-card.png)

Java and Bali account for 41 of the 50 structures. Choose the count on the map or zoom in to see them. Atlas, Java & Bali and Yogyakarta are shortcuts on one chart. The matching shortcut is highlighted. From any shortcut you can pan across Indonesia or zoom out to the whole country. You can interrupt a zoom by choosing another view or dragging the map. With reduced motion enabled, the view changes immediately. With keyboard focus on the map, + and − zoom, the arrow keys pan and 0 resets the atlas. Selecting a monument leaves the map stationary.

### Cartography and sources

The compass rose, coastal profiles and inked shores draw on [Utrecht’s Bugis sea chart](https://www.uu.nl/en/special-collections/the-treasury/maps-and-atlases/buginese-nautical-chart). Compare southern Java in the [digitised chart](https://objects.library.uu.nl/reader/1874-214137) with the coast near Pacitan. The dark pen follows modern geography. Its pressure varies and the green wash fades inland. All islands share this treatment. Compare the [two charts](https://monumental.vtjeng.com/indonesia/pen) and try the pen and wash on a straight shore, a headland and an inlet. Turn on the survey line and vary nib width, ink grain and wash spread. The coastline stays in place. Step through the [compass rose](https://monumental.vtjeng.com/indonesia/pen#rose) from its bearings to its final wash. The atlas omits the chart’s red island classification, flags and soundings.

Headings, islands, open seas and monuments use Jim Nightshade. Towns, straits, bays, rivers and marginal notes use IM Fell English Italic. Island names are red. Marine names are blue, with smaller lettering for straits and bays. Rivers are teal. Settlements use three sizes of dark ink. Peaks are ochre and monument captions are plum.

- The three chart details are from Utrecht University Library, Special Collections, *Boeginese zeekaart van de Indische Archipel*, c. 1820, VIII.C.a.2. The [scan](https://objects.library.uu.nl/reader/1874-214137) crops start at (4980, 7680) and (7300, 7790), each 760 × 490 pixels. The western rose starts at (2377, 7100) and measures 980 × 992 pixels in the scan. The atlas views show Pacitan and the Lombok Strait.
- The ranking, descriptions, approximate positions and reference links come from [Indonesia before 1800](https://indonesia-before-1800-atlas.grey-otter-8644.chatgpt.site/). Towns are selected from its GeoNames data, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- The additional settlements and summits are selected and adapted from [GeoNames](https://www.geonames.org/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The 652 named peaks use reported elevations or terrain estimates, with heights for [Agung](https://volcano.si.edu/volcano.cfm?vn=264020) and [Colo](https://volcano.si.edu/volcano.cfm?vn=266010) from the Smithsonian Global Volcanism Program. Silhouettes grow faster in height than width up to 4,000 metres. Run `python tools/gazetteer.py ID.zip` with the [Indonesia export](https://download.geonames.org/export/dump/ID.zip) to rebuild the local detail.
- [Natural Earth](https://www.naturalearthdata.com/) supplies borders, regional rivers, selected roads and the base coastline. [SRTM Water Body Data](https://doi.org/10.5066/F79G5K8R) adds finer shores around Java, Bali, Buton, the Banda Islands and Bengkulu. Indonesian river lines and water surfaces, including modern reservoirs, are selected and simplified from the World Bank and ESMAP’s [Indonesia Small Hydro GIS Database](https://datacatalog.worldbank.org/search/dataset/0042082/indonesia-small-hydro-gis-database) (2017, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). To rebuild with pyshp, Shapely 2 and curl, run `python tools/archipelago.py DIRECTORY` with the extracted 1:10m admin 0 countries, roads and rivers/lake centerlines shapefiles. The first run also caches [shoreline tiles](https://srtm.kurviger.de/SWBD/SWBDeast/) and river data in that directory. Run `node tests/shoreline.cjs` to check close-up geometry, island coverage, bank connections, reveal order all the way to the coast and river weights at four Bali confluences.
- [Image credits and licences](indonesia/photographs.js) also appear beside each image. The images are resized and converted to WebP. Preserve their individual terms. In particular, the Sendang Duwur photograph by Panggah Ardiyansyah is [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The cover painting by G. B. Hooijer is in the public domain.

## Volume I · Monumental India

[Open the atlas](https://monumental.vtjeng.com/india/) · [Visit Ellora](https://monumental.vtjeng.com/india/#ellora-kailasa-temple) · [Social card](dist/social-card.png)

Fifty Hindu, Buddhist and Jain monuments built largely before 1500. A visitor can follow a sculpted procession at Sanchi, look for the painted bodhisattvas of Ajanta or see how the builders of Kailasa cut a temple out of a cliff. The ranking gives architectural invention, artistic merit and religious history priority over ease of travel and geographic coverage.

### Using the atlas

- Select a number or an index entry to open its notes. The map stays in place. **Centre on map** brings the pin into view.
- Zoom with the wheel, pinch or use **+** and **−**. Press **0** with the map focused to fit India.
- Filter by tradition, search by name or place, and swipe between entries on a phone.
- **Copy link** shares a particular monument. A URL such as [the western Himalaya](https://monumental.vtjeng.com/india/?view=32.65,77.5,6.5) can also supply latitude, longitude and zoom.

### Views

| Full atlas | Himalayan relief | Mobile entry |
| --- | --- | --- |
| [![Overview of India](dist/demo/atlas.jpg)](dist/demo/atlas.jpg) | [![Ladakh and Himachal Pradesh](dist/demo/mountain-detail.jpg)](dist/demo/mountain-detail.jpg) | [![Kailasa Temple on a phone](dist/demo/mobile-entry.jpg)](dist/demo/mobile-entry.jpg) |

### Run India independently

Serve the checked-in static files with `python3 -m http.server 8000 --directory dist` and open <http://localhost:8000/>. No API key or build step is needed. Cloudflare Workers Builds publishes the atlas at [monumental-india.vtjeng.com](https://monumental.vtjeng.com/india/).

Run the node checks from the repository root with `for test in tests/*.cjs; do node "$test" || exit 1; done`. The optional timing and clutter comparisons in `tests/bench.sh` need an earlier Git revision containing the full atlas.

### Cartography and sources

The lettering and washes take their cues from the 1909 *Imperial Gazetteer of India*. The borders and place names are modern. The equidistant conic projection uses standard parallels at 12° and 32° N. [Edward Stanford’s 1901 India North](https://www.davidrumsey.com/luna/servlet/detail/RUMSEY~8~1~34290~1171205%3AIndia-North-) shows the period convention for hachures.

- [Natural Earth](https://www.naturalearthdata.com/) supplies the generalised borders, hydrography and transport networks. The map follows its de facto boundary treatment. Run `python3 tools/linework.py DIRECTORY` with GDAL, Node and the extracted 1:10m shapefiles to rebuild the plate. Natural Earth river numbers tie the timing of each fine course together through changes of name and lake crossings. The three heavier river weights remain visible from the opening view.
- [GeoNames](https://www.geonames.org/) supplies additional towns, terrain labels and elevation samples under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The hachures approximate direction and relative steepness from irregularly sampled elevations. Coverage varies. To regenerate the slope table, install NumPy and SciPy and run `python3 tools/relief.py IN.zip` with the [India export](https://download.geonames.org/export/dump/IN.zip).
- Site positions are approximate and draw on published inventories, monument records and [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
- The engravings come from James Fergusson’s [History of Indian and Eastern Architecture](https://www.gutenberg.org/ebooks/61178) (1891). The 26 photographs have individual attribution, source and rights statements in [the photograph catalogue](dist/photographs.js) and beside each illustration. Retain the original credits and applicable licence terms when reusing images.
- [Fonts and their licences](dist/fonts/) accompany the site. The title uses Source Serif 4. Old Standard TT sets the cities, waterways, scale and legend. The province capitals are drawn from the historical plates.

### Refresh India previews

The three README images live in `dist/demo/` and are served at `/india/demo/`. The card is served at `/india/social-card.png`. After a visible change install the versions in `tools/requirements.txt`, install Chromium with `python3 -m playwright install chromium`, and install Inkscape and ImageMagick. Run `python3 tools/captures.py --refresh` from the repository root. Review the results before committing them. Run `python3 tools/captures.py` to compare against the committed views without overwriting them. The script starts and stops its own static server.

## Deployment

Cloudflare watches this repository from its root. Pushes to `main` run `npm run build` and `npx wrangler deploy`. Other branches use `npm run build` and `npx wrangler preview` for isolated public previews. GitHub Actions runs the atlas and screenshot checks separately.

The production hostname is defined in `wrangler.jsonc`. To check a release locally, use Node 22 or newer and run `npm ci`, `npm test`, `npm run build` and `npx wrangler deploy --dry-run`. The build stages only browser assets from the three source directories into `public/`. Keep source, credentials and build tools outside those directories.
