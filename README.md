# Monumental India

[Open the atlas](https://monumental-india.vtjeng.com/) · [Visit Ellora](https://monumental-india.vtjeng.com/#ellora-kailasa-temple) · [Social card](dist/social-card.png)

Fifty Hindu, Buddhist and Jain monuments built largely before 1500. A visitor can follow a sculpted procession at Sanchi, look for the painted bodhisattvas of Ajanta or see how the builders of Kailasa cut a temple out of a cliff. The ranking gives architectural invention, artistic merit and religious history priority over ease of travel and geographic coverage.

## Using the atlas

- Select a number or an index entry to open its notes. The map stays in place. **Centre on map** brings the pin into view.
- Zoom with the wheel, pinch or use **+** and **−**. Press **0** with the map focused to fit India.
- Filter by tradition, search by name or place, and swipe between entries on a phone.
- **Copy link** shares a particular monument. A URL such as [the western Himalaya](https://monumental-india.vtjeng.com/?view=32.65,77.5,6.5) can also supply latitude, longitude and zoom.

## Views

| Full atlas | Himalayan relief | Mobile entry |
| --- | --- | --- |
| [![Overview of India](dist/demo/atlas.jpg)](dist/demo/atlas.jpg) | [![Ladakh and Himachal Pradesh](dist/demo/mountain-detail.jpg)](dist/demo/mountain-detail.jpg) | [![Kailasa Temple on a phone](dist/demo/mobile-entry.jpg)](dist/demo/mobile-entry.jpg) |

## Run locally

Serve the checked-in static files with `python3 -m http.server 8000 --directory dist` and open <http://localhost:8000/>. No API key or build step is needed. Cloudflare Workers Builds publishes the atlas at [monumental-india.vtjeng.com](https://monumental-india.vtjeng.com/).

Run the node checks from the repository root with `for test in tests/*.cjs; do node "$test" || exit 1; done`. The optional timing and clutter comparisons in `tests/bench.sh` need an earlier Git revision containing the full atlas.

## Cartography and sources

The lettering and washes take their cues from the 1909 *Imperial Gazetteer of India*. The borders and place names are modern. The equidistant conic projection uses standard parallels at 12° and 32° N. [Edward Stanford’s 1901 India North](https://www.davidrumsey.com/luna/servlet/detail/RUMSEY~8~1~34290~1171205%3AIndia-North-) shows the period convention for hachures.

- [Natural Earth](https://www.naturalearthdata.com/) supplies the generalised borders, hydrography and transport networks. The map follows its de facto boundary treatment.
- [GeoNames](https://www.geonames.org/) supplies additional towns, terrain labels and elevation samples under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The hachures approximate direction and relative steepness from irregularly sampled elevations. Coverage varies. To regenerate the slope table, install NumPy and SciPy and run `python3 tools/relief.py IN.zip` with the [India export](https://download.geonames.org/export/dump/IN.zip).
- Site positions are approximate and draw on published inventories, monument records and [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
- The engravings come from James Fergusson’s [History of Indian and Eastern Architecture](https://www.gutenberg.org/ebooks/61178) (1891). The 26 photographs have individual attribution, source and rights statements in [the photograph catalogue](dist/photographs.js) and beside each illustration. Retain the original credits and applicable licence terms when reusing images.
- [Fonts and their licences](dist/fonts/) accompany the site. The title uses Source Serif 4. The province capitals are drawn from the historical plates.

## Refresh the previews

The three README images live in `dist/demo/` and are served at `/demo/`. The card is served at `/social-card.png`. After a visible change install the versions in `tools/requirements.txt`, install Chromium with `python3 -m playwright install chromium`, and install Inkscape and ImageMagick. Run `python3 tools/captures.py --refresh` from the repository root. Review the results before committing them. Run `python3 tools/captures.py` to compare against the committed views without overwriting them. The script starts and stops its own static server.

## Deployment

Cloudflare watches this repository from its root. Pushes to `main` run `npm run build` and `npx wrangler deploy`. Other branches use `npm run build` and `npx wrangler preview` for isolated public previews. GitHub Actions runs the atlas and screenshot checks separately.

The production hostname is defined in `wrangler.jsonc`. To check a release locally, use Node 22 or newer and run `npm ci`, `npm test`, `npm run build` and `npx wrangler deploy --dry-run`. The build stages only browser assets from `dist/` into `public/`. Keep source, credentials and build tools outside those directories.
