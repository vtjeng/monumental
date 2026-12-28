# An Atlas of Monuments

[Contents](https://monumental.vtjeng.com/) · [India](https://monumental.vtjeng.com/india/) · [Indonesia](https://monumental.vtjeng.com/indonesia/) · [Japan](https://monumental.vtjeng.com/japan/)

Each volume pairs a selection of monuments with a map inspired by a different cartographic tradition. AI generated the rankings and descriptions. Each entry links to further reading.

[![Map details from India, Indonesia and Japan](series/social-card.png)](https://monumental.vtjeng.com/)

Choose a monument from the searchable index or select its symbol on the map to open its entry. You can search the index and read entries while the map loads. Some maps offer shortcuts to particular regions. Each shortcut takes you to a view of the same map. The active shortcut is highlighted.

A draggable divider separates the map from the index or open entry. Drag it sideways on a wide screen or vertically on a phone. Press Escape during a drag to undo it. With the divider focused, use the arrow keys to resize. Double-click, double-tap or press Enter to restore the original split. The tab remembers a separate proportion for each layout across volumes.

## Run the collection

Run `npm run build` and `python3 -m http.server 8000 --directory public`, then open <http://localhost:8000/>. No API key is needed.

The contents page lives in `series/`. Each volume supplies the code that draws its map (the renderer), its geographic data and its illustrations. The build copies the reader, controls, zoom helpers, styles and fonts from `shared/` into each volume and rejects files that shadow them.

Run `npm test` to build and check the collection. Install the [Python requirements](tools/requirements.txt) and Chromium, then run `python tools/volumes.py` to exercise the maps in a browser. Set `CHROMIUM` to use a local executable.

Run `python tools/volumes.py --cards` to regenerate the four [social cards](tools/cards.html), the Kyoto map detail and the icons for Indonesia and Japan. Use `--refresh` to regenerate these assets and the other map details, then run the browser checks.

### Benchmark loading and resizing

After installing the [Python requirements](tools/requirements.txt) and Chromium, run the [benchmark](tools/benchmark.py) from the checkout root.

```sh
npm run build
python tools/benchmark.py --runs 3 --json test-results/benchmark.json
```

To compare two builds, add `--compare /path/to/other/public`. Each build must include every volume listed in [the registry](tools/volumes.json). The script alternates the order of the builds, opens a fresh browser context for each run and drags the divider between the map and the index in 20 steps with a mouse or emulated touch. Run on the same idle machine. Local serving leaves out internet latency.

The table reports median times in milliseconds. Index and map record when the browser first reports each pane ready during a frame callback. Load gap is the longest interval between callbacks before the drag. Drag p95 is the 95th percentile during the drag. Live counts runs where the pane changed size before release.

After release, layout measures when the map dimensions settle and detail measures when the renderer marks the drawing complete. Paint uses Chromium’s next presentation time for the release event. Chromium can omit short events, so the table counts reported events under Seen and uses a dash for missing data. The JSON includes each run’s frame times.

## Drawing the maps

### What each map should offer

Make a beautiful map. It should be worth exploring even before the reader chooses a monument. The composition, lettering and drawing should reward sustained attention.

Draw on a local cartographic tradition to give each volume a distinctive appearance. Keep the way readers move between the map, index and entries familiar across volumes.

Show how a monument’s setting helps explain its design or use. For example, a map might show the pass a fortress guarded, the cliff into which a temple was cut or the springs that fed a palace garden.

[Plan the volume](#plan-a-new-map) and [try a small working map](#add-a-volume) before you [build the full sheet](#build-the-geography). If a reader reports an error, [look for similar cases](#find-discrepancies-across-the-sheet). Use the [handoff checklist](#before-handoff) to decide what still needs work.

### Design principles

#### Understand the place

- **Cartographic tradition.** Choose one or more historical maps that offer a way to understand the region. Find out who made them, whom they served and what they emphasised. Let that guide both what you show and how you draw it.
- **Time.** Tell readers which period the map depicts. Distinguish the landscape in which a monument was built from later features that help readers locate it today.
- **Accuracy and uncertainty.** Borrow the historical map’s visual language. Use evidence for the period depicted to locate features and boundaries. Show only as much precision as the evidence supports. Make clear when a location is approximate or a landscape is a reconstruction.

#### Compose the map

- **Composition.** Consider the shape of the land, the distribution of detail, the lettering, the ornaments and the spaces between them. Give the eye room to rest.
- **Selection.** Choose details that help readers recognise a place, understand it or enjoy exploring it. Leave space where more detail would obscure what is already there.
- **Prominence.** Make monuments easy to find while giving readers enough geographic detail to explore their surroundings independently. A small pilgrimage town may merit a larger label than a nearby city.
- **Variety.** Look for discoveries beyond settlement names, even in two close-ups of the same plain. Let the evidence and composition guide the choice. A sparse view can be right for the place.

#### Make the geography intelligible

- **Generalisation.** Simplify the geography to suit the scale. Preserve the shapes and relationships that make a place recognisable or explain its significance. A river can lose minor bends while retaining the bend around which a town grew.
- **Continuity.** Preserve connections and separations. A bridge can carry a road over a railway without connecting the two. Readers should be able to follow a route or trace a river downstream. If the evidence runs out, make the gap clear.
- **Association.** Make it clear what each name identifies, which site a symbol marks and where a line leads.
- **Consistency of meaning.** Once readers learn what a symbol, colour or style of lettering means, they should be able to recognise it elsewhere on the map and at other scales.
- **Accessibility.** Make essential distinctions clear without relying on colour alone. In each entry, explain how the setting matters so readers can discover that relationship without seeing the map.

#### Support exploration

- **Pace.** Introduce detail as space opens up. Stagger features of equal prominence if showing them together would crowd the view.
- **Visibility.** As readers zoom in, a feature that disappears must not reappear. This rule applies while its location remains in view and clear of controls.
- **Changes of form.** Consider how a feature might reveal more of its character as readers zoom in. A settlement might grow from a dot into a small drawing of its buildings, a river from a single line into two banks, or a mountain symbol into a drawing of its ridges. Make the transition smooth in both directions and keep the feature recognisable throughout.
- **Position.** Keep labels, symbols and drawn details anchored to their geographic features. Readers should be able to follow the same landmark as they pan and zoom.
- **Orientation.** Choose landmarks readers can recognise at successive scales. A shortcut changes the view of the same map. Show when it is active and let readers zoom out to the whole region.
- **Control.** Keep the map still while a reader browses entries. If the selected place is outside the view, say so and offer to centre it. Make requested movements easy to follow, interrupt and reverse.
- **Navigation.** Give readers a way to pan, zoom and resize the panes with the keyboard and another with simple clicks or taps.

### Plan a new map

- **Choose a focus.** What should readers come to understand about this region through its monuments? Decide which places and periods the map should cover and which relationships to bring out.
- **Read the entries.** Where a feature helps explain a monument, look for a scale at which readers can see both together. If the landscape has changed, decide how the map or entry will show that change.
- **Study each source map.** What did its maker want readers to see? A route map might organise places by the order in which a traveller encounters them. Decide how to carry that idea into the composition and the experience of exploring it.
- **Choose a projection.** Readers should be able to locate each site on the ground. Which shapes, distances, directions or areas will readers compare? Limit distortion in those comparisons. Explain where you adapt a source map’s spatial conventions or use a schematic drawing.
- **Sketch several scales.** Try an opening view, a close-up and the view between them at phone and desktop sizes. Try an area away from the monuments too. What would a reader recognise from the wider view? What would make them want to look closer?
- **Design the symbols.** Try a few symbols drawn from local architecture or landscape. Decide what each represents. A cluster of roofs can stand for a town without claiming to show its street plan.
- **Choose what to reveal.** Look for the detail that makes a closer view worth exploring. It might be a more precise outline or an explanation of a place name. Keep a simple symbol where it still serves the reader.
- **Allow for crowded places.** If you enlarge or move a symbol to make it legible, keep its connection to the site clear. A fine line can link a displaced number to the site.

### Add a volume

Start with a small area that tests a difficult part of the design. Put one real entry on the map with a feature that explains its setting. Before preparing the full sheet, try opening the entry, finding the site, zooming in and back out and resizing the panes on a phone and a desktop. Can you still trace the relationship between the site and its surroundings?

#### Register the volume

1. Follow the structure of an existing volume, such as [Indonesia](indonesia/index.html). Create a directory at the repository root. Link it from the [contents page](series/index.html) and add the same directory name to the [registry](tools/volumes.json). Set `mapData` to the map script, `fonts` to the opening font families and `networks` to the river and transport networks you intend to draw. Set `entries` if the site count differs from 50 and `opening` for a named starting view.
2. Supply `index.html`, the map script and a `monuments.js` that defines `sites` for the [reader](shared/reader.js). Give each selectable site a stable [entry link](shared/share.js), even if it contains several buildings. The [publication checks](tests/publication.cjs) specify the page metadata, icons and social card.
3. Run `npm run build` and [open the staged volume](#run-the-collection). The [build](tools/stage.mjs) copies the shared reader, controls and styles into the volume. Reuse the [gesture](shared/gestures.js) and [zoom](shared/zoom.js) helpers. Signal when the index and map are usable with `#panel[data-ready]` and `#map[data-ready]`, and when the detail has finished drawing with `#map[data-painted]`.

The full [browser suite](tools/volumes.py) assumes more content than the prototype. For example, `interactions` opens the 33rd entry to check that the index keeps its scroll position. For a shorter volume, adapt the test to an entry that requires scrolling, if there is one.

#### Connect the checks

- **Geography.** Adapt [`decode`](tests/map-paths.js) to read the paths the renderer uses. For instance, a route stroke supplies `{points: [x1, y1, x2, y2, …], start}`, where `start` is the scale at which it appears. Match the renderer’s projection, conversion back to geographic coordinates and rounding precision. Include the outlines and levels of detail it draws. Distinguish all displayed places from the settlements that belong to the territory for the border check.
- **Browser.** Follow [`check_zoom`](tools/volumes.py) from camera movement to the finished frame. The [view helpers](tests/positions.js) know India’s and Indonesia’s drawing engines. With a different engine, supply the equivalent camera, layout and drawing calls or use a separate adapter as [Japan](tools/japan_motion.js) does. Check [which measurements apply](#what-depends-on-the-renderer).
- **Zoom.** Record each mark’s stable identity, opacity, size and offset from its projected position in the [zoom sweep](tools/zoom_sweep.js). Use the same identifier when a feature changes form. For example, [`drawSymbol`](shared/zoom.js) can fade a dot into a drawing of buildings at the same anchor. As one form gains opacity, the other loses the same share.
- **Coverage.** Compare the decoded layers and recorded marks with the renderer’s own features at several scales. Check identities where several strokes represent one feature. Verify the new volume appears in each intended report. To verify a new test adapter, temporarily make a label disappear and reappear during zoom. Check that the test identifies the label, then undo the change. The [recorder tests](tests/zoom-sweep.cjs) alone cannot catch a missing layer.

### Build the geography

#### Choose evidence for each layer

Choose the most reliable source for each question and period. Within that constraint, start with the finest useful detail. A modern survey can locate a hill precisely and still give the wrong shore for a fort built before a reservoir filled.

- **Source record.** Alongside the generator, identify the edition, observation date, coverage, resolution, coordinate system and terms of use. Keep identifiers and original coordinates. Preserve a reproducible snapshot where permitted. For changing services, record the query and retrieval date. Keep a version identifier or checksum so you can tell if the data changes. Separate source updates from changes to the algorithm when comparing results.
- **Coverage.** Check for omissions across the sheet, including neighbouring territory, dense areas and survey seams. If a service truncates a response, request smaller areas and verify the records returned. Record gaps in coverage. Missing observations tell us nothing about whether the ground is dry or a district is empty.
- **Names.** Preserve local spelling, script, diacritics and meaningful qualifiers in the display name. Let search accept alternative spellings and names without accents. Check namesakes against the district, feature type and local sources. A present-day town and a historic stopping place can share a name and occupy different sites.

#### Prepare the drawing at each scale

Compare surveys and repair geometry when building the map so readers can pan and zoom without waiting for that work. Keep the detailed source geometry so closer views can reveal finer bends, smaller islands and narrower channels. Simplify each view from that geometry. At the opening scale, a reader should still recognise the shape of the region.

Identify the relationships that must survive simplification. Give adjoining boundaries the same edge. Keep a tributary attached to its receiving channel and both banks of a river mouth flush with the coast. Preserve the land between separate crossings. Test the coordinates after rounding and the paths after the renderer smooths them. A valid source polygon can still fold over itself on screen.

Measure the first working version to establish a baseline. For later comparisons, keep two staged builds with the same volumes. Compare asset sizes and [benchmark loading and resizing](#benchmark-loading-and-resizing) on the same device. Inspect slow frames during a drag and on release. A modest cost can be worth paying for a more accurate map if interaction stays responsive.

#### Find discrepancies across the sheet

When you spot a suspect feature, describe the error without naming the place. If a road vanishes at a lake, find every road and railway that enters water and returns to the same bank. Search the finished drawing, including areas far from monuments. Group nearby findings before deciding what to change. One misplaced bank can account for several apparently misplaced towns.

Let the features on the sheet determine which survey areas to inspect. For instance, derive the search areas from all coastal road crossings. Keep the locations that first exposed the problem as test cases. A new crossing should enter the search without anyone adding its coordinates to a list.

Compare the drawing and the surveys in both directions.

- **Start from the map.** Use the [geographic review](#run-the-checks) to locate suspect marks. A road drawn through a lake may follow dry ground.
- **Start from the survey.** Look for missing features. A road drawn on land may cross a channel the map has lost. Checking the connections between the roads we drew cannot reveal a whole missing route.

| What you see | What to check before editing |
| --- | --- |
| A town in water or across a border | Verify the identity, original position and coordinate conversion. Look for missing land, an island or a shifted boundary. Compare neighbouring records. Move the point only when evidence locates the same place elsewhere. |
| A road or railway under water | Follow the route beyond both ends of the crossing. Compare the source alignment, drawn line, surveyed banks and any bridge or causeway. Preserve genuine crossings and the approaches that lead to them. |
| A river that stops inland | Trace the downstream course through neighbouring survey records. Check for a visible destination, a missing inlet or a change from a centreline to two banks. A nearby coast alone gives no evidence of an outlet. |
| A gap or junction near a survey boundary | Compare the source, generated coordinates and drawn paths at successive scales. Check whether the surveys stop at a boundary, a bend vanished during simplification or the connecting line appears too late. |

#### Decide which repairs to automate

1. **Locate the cause.** Find the first stage where the feature goes wrong. Correct the source match, the geographic reconstruction, the level of detail or the drawing rule at that stage. If the sources disagree, check their dates, precision and provenance. Two datasets derived from one survey count as a single observation.
2. **Define when to act.** Use evidence that distinguishes the error from a genuine feature. For a revised riverbank, check both the land exposed and the water added. For a new outlet, follow a continuous surveyed channel and verify water at the proposed opening. A good match upstream can hide a sandbar at the mouth.
3. **Protect nearby features.** Trace the change between points where the surveys agree. If one bank is wrong, leave the other in place. Where a change affects both banks or a tributary, check them together. Reject a repair that loses an island, breaks another connection or puts a settlement on the wrong bank.
4. **Test discovery.** Give the generator a small invented example of the error and a similar case it should leave alone. For example, pair a missing headland with a real inlet. Change the location or reverse the path. The rule should still find the right case without a list of coordinates. Keep a real example to check the finished map.
5. **Review the result.** Compare the old and new maps at the same centre and scale. Inspect the changed features, their neighbours and some rejected cases. Match findings by location and feature. A falling total can conceal a new error elsewhere.

If a case depends on local knowledge, keep the source, record identifier and reason beside the correction. When the algorithm improves, rebuild without the correction. Remove it if the generator recovers the feature and preserves its neighbours.

When the evidence is inconclusive, keep the case open and say what observation would settle it. For network findings, [distinguish a real break from an unresolved question](#review-network-findings).

### Run the checks

Run these commands from the repository root after [installing the dependencies](#run-the-collection). The [automated workflow](.github/workflows/atlas.yml) also runs them. Reports go in `test-results/`.

| Command | What to inspect |
| --- | --- |
| `npm test` | The staged site, publication links, outlines and networks. Review `place-water.csv`, `place-borders.csv` and `route-gaps.csv`. |
| `python -m unittest discover -s tools` | Generator and review tests, including small examples where the correct result is to leave the drawing alone. |
| `python tools/geography.py` | Open `geography.html` to compare nearby findings with survey evidence. Use `geography.csv` to compare locations and measurements between builds. |
| `python tools/volumes.py` | Browser behaviour on desktop and phone. For renderers with close-up sampling, inspect `map-review.html` and `feature-variety.csv`. |

The [geographic review](tools/geography.py) uses locally available surveys in `test-results/survey/` by default. CI runs without requesting missing tiles. Check the coverage in the gallery and log, especially around proposed repairs. `python tools/geography.py --fetch-missing --fetch-bridges` requests additional data. Check what came back. A generated report can still contain unsurveyed areas.

#### What the shared checks cover

- **Reader.** The browser suite checks fonts, navigation, keyboard and touch input, [live resizing](tools/responsive.py) and use of the index while map data loads. It checks access to sites across views and the reader’s position when paging through entries.
- **Zoom.** The recorder samples in steps of at most 1%. It checks each recorded feature for a continuous visible range, abrupt changes and differences on reversal. During a change of symbol it checks the common anchor and combined opacity. It can only check the marks the renderer reports.
- **Outlines.** The [outline test](tests/outlines.cjs) looks for crossings, retraced edges and empty fills in the supplied geometry. It checks for self-crossings at the levels of simplification the decoder exposes.
- **Places.** The [water](tests/place-water.cjs) and [border](tests/place-borders.cjs) reports flag possible discrepancies. Also compare positions against surveys. A town and the drawn shoreline can agree and both be misplaced.
- **Rivers.** The [outlet test](tests/river-outlets.cjs) detects repeated reaches and checks whether groups of visible river lines connect to the sea or a visible body of water as they appear. It cannot determine flow direction or tell whether a river drawn as a body of water continues to the sea.
- **Transport.** The [route test](tests/routes.cjs) checks each supplied network separately. It detects links that appear after the stretches they connect. At full detail it also reports possible missed junctions. A spur, an overpass and a genuine break can look alike.

#### Review network findings

The [network checks](tests/map-paths.js) compare individual findings against the [river](tests/known-river-gaps.txt) and [route](tests/known-route-gaps.txt) lists. New or stale river gaps and late route connections fail the normal checks. Possible junctions trigger review. After staging, use `node tests/routes.cjs --strict` and `node tests/river-outlets.cjs --strict` to include known cases. They write `route-gaps.csv` and `river-outlets.csv` and fail if findings remain.

- **Confirmed error.** Repair the cause, verify the result and remove the resolved record. If it remains broken, report it as a defect.
- **Genuine ending or crossing.** Preserve it. If the test repeatedly mistakes it for an error, check whether the detector can distinguish the cases.
- **Uncertain case.** Compare the source, drawing and available independent evidence. If these cannot establish a connection, leave it undrawn. A reviewed unresolved gap can enter the relevant list with its location. Record the evidence, coverage limits and reason in the commit message. Never copy a report wholesale into the lists.

#### What depends on the renderer

India and Indonesia share the following browser checks. Japan uses a [separate motion test](tools/japan_motion.js) with the same zoom recorder. When adapting [the browser suite](tools/volumes.py), verify which tests run for the new volume and inspect its actual samples.

- **Position.** The [spatial test](tools/spatial.js) compares labels, pins and selected drawn details with their geographic anchors as the view changes. The [centred zoom test](tools/centred_zoom.js) follows the selected site through zoom.
- **Label spacing.** The [zoom test](tools/zoom_motion.js) measures the distance from settlement names to their symbols. Set `maxLabelGapEm` relative to the type size where the style calls for a limit. Check ambiguous associations by eye.
- **Clutter.** The [contrast test](tests/clutter.js) samples the journey to a monument and five close-ups, including a cluster and an isolated site. Calibrate limits to the drawing style. A sudden rise in contrast can reveal a crowded view. It cannot establish that a name is legible.
- **Variety.** The [district sampler](tests/variety.js) looks beyond the monuments. Include busy and sparse views at several scales. Add `reviewAreas` for places the sample misses. Review a change in the mix of features against the sources. Keep a sparse view when it fits the place.
- **River density.** For maps with `riverSites`, the [river ink test](tests/river-ink.js) compares the darkness of the lines at successive scales and on the way back out. Select locations with different densities of waterways, including a confluence. Calibrate against the isolated river layer as [India](tools/india_river_density.js) and [Indonesia](tools/river_density.js) do.

### Check a new map

The design principles apply to every volume. Choose from the examples below according to what the map shows and how readers explore it. Automate measurable outcomes in `tests/*.cjs` or [the browser suite](tools/volumes.py). Use the sources and the drawing to judge ambiguous cases.

#### Geography and scale

- **Projection.** Measure the distortion that matters for the comparisons you chose. For distances, compare map and ground measurements near the centre and edges in several directions. If you draw a scale bar, check it at the location it represents as the view changes.
- **Geographic relationships.** Compare simplified features with the source at each change of detail. Check that nearby islands stay separate, adjoining regions share an edge and sites stay on the correct bank of a river.
- **Outlines.** At maximum zoom, inspect bends, junctions and straight boundaries. Check wide and tall panes for false borders at the edges of the source data.

#### Drawing

- **Changes of form.** If a feature uses several drawings, check each form and their combined visibility. Look for a blank interval or a moment when one feature appears to be two.
- **Label placement.** [Reserve space](shared/zoom.js) for labels, pins and symbols that appear later. Check for overlaps with the map fonts loaded. Include the space cleared around letters.
- **Label association.** Keep unlinked names close to their symbols, including at maximum zoom. Where the tradition uses leaders, numbered keys or a marginal register, follow each reference to its feature. Check ambiguous cases such as a name across a river from its town.
- **Local contrast.** Measure the contrast of essential lettering and symbols against their immediate backgrounds, including the darkest paper and busiest terrain.
- **Drawing techniques.** Test the effects you borrow from the historical map. For example, where a pen line and a wash follow the same shore, [check that they vary independently](tests/shoreline.cjs).

#### Routes and rivers

- **Through routes.** Check each important route from the scale where the whole route should be visible. The [route test](tests/routes.cjs) checks a road when roads first appear, a railway when railways first appear. For routes meant to be complete then, supply the source, bounds and ordered stops in `corridors` in the [registry](tools/volumes.json). Test routes revealed later at their intended scale. Choose stops that rule out a distant detour. Preserve genuine termini.
- **Crossings.** Compare a junction with a crossing where the routes pass over or under one another. Check that readers can tell where they can change routes.
- **River courses.** Introduce tributaries gradually where showing them together would crowd the map. Where the downstream course is known, show it by the time the upstream branches appear. Keep a course continuous through changes of name, reservoirs and changes of drawing style. In tidal or branching networks, follow the documented connections and identify seasonal or uncertain flows.
- **River endings.** Trace each visible course to the sea, a visible lake or another documented destination. Check both banks of a broad mouth after rounding. If a river goes underground, mark where it disappears. Where coverage ends or the map shows only a selected reach, make the continuation or uncertainty clear. A line should never suggest a physical ending for which there is no evidence.
- **River widths.** Where line weight conveys a known hierarchy, keep the receiving channel at least as wide as either tributary. Continue the heavier line up the main stem if the evidence identifies one. Where the map shows actual banks, follow the surveyed widths.

#### Interaction

- **Search.** Try a local spelling, an alternative name and a named building within a group. Check that the result opens the intended entry or offers to show the place on the map.
- **Selection.** Check overlapping tap targets and keyboard focus. Hidden marks should intercept neither taps nor focus. Open and close an entry at a crowded site. The centred site and its name should remain easy to find.
- **Centred zoom.** If a symbol is displaced, centre the site and zoom with the keyboard and buttons. Keep the site itself in view until the reader moves elsewhere.
- **Pointer zoom.** Check that the geographic point under the pointer stays in place as you zoom.
- **Panning.** Pan at a fixed scale. Labels attached to features should hold their positions relative to those features while they remain in view and clear of controls. If a key stays beside the map, check its references as the view moves.
- **Shortcuts.** Check that readers can pan from each shortcut to the rest of the map.
- **Same view by different routes.** Reach the same centre and scale by zooming and panning in different orders. Try a shortcut too, if available. With the same filters and selection, the visible features, their positions and their opacity should match.
- **Transitions.** The zoom test samples drawing calls. Compare consecutive frames on screen as features appear or change. Look for a flash, a jump or a brief overlap that obscures another feature.
- **Movement.** Interrupt a move with a drag or a new destination. Check that the old movement stops. With reduced motion enabled, go straight to the requested view.
- **Alternative controls.** Pan, zoom and resize the panes using only clicks or taps, without dragging or pinching. Repeat using only the keyboard. Enlarge the text and check that controls and search results remain usable.
- **Resizing.** Drag the divider between the map and the index both ways. The drawing should fill the pane throughout. Compare the last frame of the drag with the first frames after release. The centre, scale and visible labels should stay steady.

### What to review by eye

Compare phone and desktop views. Start with the opening map. Sample crowded and sparse areas, sites of different prominence and districts away from the itinerary. Include places the automated review left unflagged.

- **Composition.** Look at the whole map with its title, key and controls in wide and tall panes. Where does your eye go first? Does anything compete with the subject?
- **Background.** Can you distinguish land from water and pick out the main features against the terrain and paper texture?
- **Style across scales.** View the new map alongside its historical sources. Start with the whole sheets, then zoom in on each in stages. Do the drawing and lettering still reflect the chosen tradition? What do the borrowed conventions help the reader see?
- **Changes of form.** Zoom slowly in and out. Does one form give way smoothly to the next? Can you follow the feature without having to find it again? If a dot gives way to a drawing of a town, the two marks should never suggest separate towns.
- **Visual variety.** Inspect close-ups of similar terrain, such as two parts of the same plain. In each view, what can the reader discover beyond town names? If settlements dominate, revisit the sources. What else could you draw to show how the land took shape or how people have used it?
- **Visual hierarchy.** Can you find a monument and then trace the feature that explains its setting? Adjust the emphasis if either is hard to find.
- **Meaning.** Compare similar symbols at different scales. Explain unfamiliar conventions in the key or the map notes. Check that essential distinctions and the current selection remain clear without colour.
- **Association.** In a crowded area, follow each label or displaced symbol to its feature. Could a reader reasonably match it to a neighbour instead?
- **Lettering.** Read each name in context. Check for lost accents, truncated descriptions and duplicate names that could suggest two places. Can readers tell which words belong together and how far a named region extends?
- **Legibility.** Read the smallest and most steeply angled names at their intended size on a phone. Check that the space cleared around them leaves nearby features intact.
- **Symbol size.** At each scale, make symbols large enough to recognise and small enough to leave nearby features and names clear. Limit any exaggeration that could mislead readers about the height or extent of a feature.
- **Line styles.** Where different kinds of lines run close together, can readers follow each one? Try tracing a road beside a railway or a river.
- **Line contrast.** Check that the finest lines remain visible against the paper, especially where the texture is darkest.
- **Drawing techniques.** Inspect the marks at close range. A ruled line should stay straight. The edge of a stamped letter should follow the shape of the stamp.

### Review with a reader

When a reader is available, invite them to explore without coaching. Ask the first question before suggesting where to look. Choose a label, a monument and a close-up for the later questions. Note what the reader recognises, where they hesitate and what they misinterpret.

1. What did you notice first?
2. What did you discover while exploring an area away from the monuments?
3. Which feature does this name belong to?
4. How does the setting help explain why this monument was built here?
5. After exploring this close-up, can you locate it again on the whole map?
6. Which parts of the landscape would have existed when the monument was built? What clues does the map give you?

Check answers about the geography and history against the sources. Record mistakes separately from how quickly readers finish or how easy they find the task.

In a session with a screen reader user, ask them to find an entry and explain how the setting matters using the text alone.

### Check the sources

- **Attribution.** In this README, list the historical maps and datasets under the volume’s “Cartography and sources” heading. Explain what each contributed and why you adapted or left out significant conventions. Record the projection and why it suits this volume.
- **Geographic data.** Check that each feature, boundary and annotation has a source. Flag gaps in coverage that readers could mistake for an absence of features.
- **Disagreement.** Where sources disagree over a name, boundary or location in a way that matters to readers, explain the choice and uncertainty in the volume’s map notes.
- **Names.** If readers may know a monument or its location by another name, give its language or period in the entry. Check that a search for either name finds the entry.
- **Dates.** Distinguish the date of each historical map from the period its information describes. Check that readers can tell which features are modern, particularly where the landscape has changed since a monument was built.
- **River connections.** Check inferred joins and underground disappearances against a second source. If the sources show a different inland destination, such as a wetland, draw it where the river ends.

### Before handoff

- **Verify the reader and drawing.** [Run the checks](#run-the-checks) and inspect the actual map. Confirm that readers can find the sites, keep their bearings and follow the features that explain the monuments. Resolve regressions and anything that prevents readers from completing those tasks before calling the volume ready.
- **Account for gaps.** In the handoff, identify which layers and views you tested, any checks that did not run and any material limits on survey coverage. Separate unresolved evidence from known defects. A review flag alone need not delay a volume.
- **Describe the review.** Say which views you inspected and what changed as a result. Distinguish your own walkthrough from observations by readers. Say if no reader took part.

## Volume III · Monumental Japan

[Open the atlas](https://monumental.vtjeng.com/japan/) · [Social card](japan/social-card.png)

Japan groups a hundred structures into 87 sites. The opening view shows Kyoto. The Japan shortcut fits the country. A site drawing can bring several buildings closer together. The building guide identifies the structures in the selection.

### Cartography and sources

Road and provincial maps from around 1700 inspired the drawings and lettering. The [reader’s map notes](japan/index.html) explain the use of coloured ovals and credit the sources for the roads and post towns of the Edo period. The [generator](tools/japan.py) combines these routes with modern shores, lakes and rivers from Global Map Japan and national lake and river surveys. It also uses radar and satellite water observations to refine the banks.

### Is that corner a harbour?

A square step north of Nakijin Castle raised the possibility of a harbour. Radar and satellite observations both showed land beyond the corner and an inlet farther east. The [coastal check](tools/coastal_roads.py) now searches near coastal sites as well as roads. A channel visible in either survey can rule out filling an apparent gap in the land.

## Volume II · Monumental Indonesia

[Visit Borobudur](https://monumental.vtjeng.com/indonesia/#borobudur) · [Social card](indonesia/social-card.png)

Java and Bali account for 41 of the 50 structures. Choose the count on the map or zoom in to see them. Atlas, Java & Bali and Yogyakarta are shortcuts on one chart. The matching shortcut is highlighted. From any shortcut you can pan across Indonesia or zoom out to the whole country. You can interrupt a zoom by choosing another view or dragging the map. With reduced motion enabled, the view changes immediately. With keyboard focus on the map, + and − zoom, the arrow keys pan and 0 resets the atlas. Selecting a monument leaves the map stationary.

### Cartography and sources

The compass rose, coastal profiles and inked shores draw on [Utrecht’s Bugis sea chart](https://www.uu.nl/en/special-collections/the-treasury/maps-and-atlases/buginese-nautical-chart). Compare southern Java in the [digitised chart](https://objects.library.uu.nl/reader/1874-214137) with the coast near Pacitan. The dark pen follows modern geography. Its pressure varies and the green wash fades inland. All islands share this treatment. Compare the [two charts](https://monumental.vtjeng.com/indonesia/pen) and try the pen and wash on a straight shore, a headland and an inlet. Turn on the survey line and vary nib width, ink grain and wash spread. The coastline stays in place. Step through the [compass rose](https://monumental.vtjeng.com/indonesia/pen#rose) from its bearings to its final wash. The atlas omits the chart’s red island classification, flags and soundings.

Headings, islands, open seas and monuments use Jim Nightshade. Towns, straits, bays, rivers and marginal notes use IM Fell English Italic. Island names are red. Marine names are blue, with smaller lettering for straits and bays. Rivers are teal. Settlements use three sizes of dark ink. Peaks are ochre and monument captions are plum.

- The three chart details are from Utrecht University Library, Special Collections, *Boeginese zeekaart van de Indische Archipel*, c. 1820, VIII.C.a.2. The [scan](https://objects.library.uu.nl/reader/1874-214137) crops start at (4980, 7680) and (7300, 7790), each 760 × 490 pixels. The western rose starts at (2377, 7100) and measures 980 × 992 pixels in the scan. The atlas views show Pacitan and the Lombok Strait.
- The ranking, descriptions, approximate positions and reference links come from [Indonesia before 1800](https://indonesia-before-1800-atlas.grey-otter-8644.chatgpt.site/). Towns are selected from its GeoNames data, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- The additional settlements and summits are selected and adapted from [GeoNames](https://www.geonames.org/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The 652 named peaks use reported elevations or terrain estimates, with heights for [Agung](https://volcano.si.edu/volcano.cfm?vn=264020) and [Colo](https://volcano.si.edu/volcano.cfm?vn=266010) from the Smithsonian Global Volcanism Program. Silhouettes grow faster in height than width up to 4,000 metres. Run `python tools/gazetteer.py ID.zip` with the [Indonesia export](https://download.geonames.org/export/dump/ID.zip) to rebuild the local detail.
- [Natural Earth](https://www.naturalearthdata.com/) supplies borders, regional rivers, selected roads and the base coastline. [SRTM Water Body Data](https://doi.org/10.5066/F79G5K8R) adds finer shores around Java, Bali, Buton, the Banda Islands and Bengkulu. Indonesian river lines and water surfaces, including modern reservoirs, are selected and simplified from the World Bank and ESMAP’s [Indonesia Small Hydro GIS Database](https://datacatalog.worldbank.org/search/dataset/0042082/indonesia-small-hydro-gis-database) (2017, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). To rebuild with the [Python dependencies](tools/requirements.txt), Node and curl, run `python tools/archipelago.py DIRECTORY` with the extracted 1:10m admin 0 countries, roads and rivers/lake centerlines shapefiles. The first run also caches [shoreline tiles](https://srtm.kurviger.de/SWBD/SWBDeast/) and river data in that directory. Run `node tests/shoreline.cjs` to check close-up geometry, island coverage, bank connections, reveal order all the way to the coast and river weights at four Bali confluences.
- The [Indonesian shoreline survey](tools/big_coast.py) uses BIG’s Rupabumi Indonesia data. The atlas also uses BIG’s river and boundary surveys, Bina Marga’s national roads, USGS Global Islands and OpenStreetMap. The [chart data](indonesia/coasts.js) credits the surveys used to check crossings, drainage and shorelines.
- [Indonesia’s generator](tools/archipelago.py) checks river connections against [HydroRIVERS v1.0](https://www.hydrosheds.org/products/hydrorivers) (HydroSHEDS, [Lehner & Grill, 2013](https://doi.org/10.1002/hyp.9740)) and records two inferred links in West Java. The [chart test](tools/river_density.js) checks the median river coverage and the darkest sample.
- [Image credits and licences](indonesia/photographs.js) also appear beside each image. The images are resized and converted to WebP. Preserve their individual terms. In particular, the Sendang Duwur photograph by Panggah Ardiyansyah is [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The cover painting by G. B. Hooijer is in the public domain.

### Does the road still cross the pass?

A reader could follow the road inland from Padang and then lose it in the mountains. Checking for disconnected line ends alone can miss an omitted section when another route connects the same towns. The [Padang–Lubuk Selasih–Solok check](tools/volumes.json) follows the surveyed road through the pass.

## Volume I · Monumental India

[Open the atlas](https://monumental.vtjeng.com/india/) · [Visit Ellora](https://monumental.vtjeng.com/india/#ellora-kailasa-temple) · [Social card](india/social-card.png)

Fifty Hindu, Buddhist and Jain monuments built largely before 1500. A visitor can follow a sculpted procession at Sanchi, look for the painted bodhisattvas of Ajanta or see how the builders of Kailasa cut a temple out of a cliff. The ranking gives architectural invention, artistic merit and religious history priority over ease of travel and geographic coverage.

### Using the atlas

- Select a number or an index entry to open its notes. The map stays in place. **Centre on map** brings the pin into view.
- Zoom with the wheel, pinch or use **+** and **−**. Press **0** with the map focused to fit India.
- Filter by tradition, search by name or place, and swipe between entries on a phone.
- **Copy link** shares a particular monument. A URL such as [the western Himalaya](https://monumental.vtjeng.com/india/?view=32.65,77.5,6.5) can also supply latitude, longitude and zoom.

### Views

| Full atlas | Himalayan relief | Mobile entry |
| --- | --- | --- |
| [![Overview of India](india/demo/atlas.jpg)](india/demo/atlas.jpg) | [![Ladakh and Himachal Pradesh](india/demo/mountain-detail.jpg)](india/demo/mountain-detail.jpg) | [![Kailasa Temple on a phone](india/demo/mobile-entry.jpg)](india/demo/mobile-entry.jpg) |

### Run India independently

Run `npm run build`, then `python3 -m http.server 8000 --directory public/india` and open <http://localhost:8000/>.

Run `npm test` from the repository root to build and check the atlas. To compare two revisions of the India map, run `sh tests/bench.sh REVISION` with an earlier Git revision containing the full atlas. Open `/bench.html` on the local server for timings or `/bench.html?clutter` for contrast at matching views.

### Cartography and sources

The lettering and washes take their cues from the 1909 *Imperial Gazetteer of India*. The borders and place names are modern. The equidistant conic projection uses standard parallels at 12° and 32° N. [Edward Stanford’s 1901 India North](https://www.davidrumsey.com/luna/servlet/detail/RUMSEY~8~1~34290~1171205%3AIndia-North-) shows the period convention for hachures.

- [Natural Earth](https://www.naturalearthdata.com/) supplies the generalised borders, hydrography and transport networks. The map follows its de facto boundary treatment. Run `python3 tools/linework.py DIRECTORY` with the [Python dependencies](tools/requirements.txt), Node and the extracted 1:10m shapefiles to rebuild the plate. Natural Earth river numbers tie the timing of each fine course together through changes of name and lake crossings. The three heavier river weights remain visible from the opening view.
- The [plate data](india/geometry.js) credits the Survey of India boundary data, USGS island and radar surveys, OpenStreetMap, ESA WorldCover and historical water observations used to check the drawing.
- [India’s generator](tools/linework.py) uses the junction of the Bhima and Krishna from [HydroRIVERS v1.0](https://www.hydrosheds.org/products/hydrorivers) (HydroSHEDS, [Lehner & Grill, 2013](https://doi.org/10.1002/hyp.9740)) and retains local river courses in Punjab. The [river test for this drawing style](tools/india_river_density.js) checks changes at each location.
- [GeoNames](https://www.geonames.org/) supplies additional towns, terrain labels and elevation samples under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The hachures approximate direction and relative steepness from irregularly sampled elevations. Coverage varies. To regenerate the slope table, install NumPy and SciPy and run `python3 tools/relief.py IN.zip` with the [India export](https://download.geonames.org/export/dump/IN.zip).
- Site positions are approximate and draw on published inventories, monument records and [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
- The engravings come from James Fergusson’s [History of Indian and Eastern Architecture](https://www.gutenberg.org/ebooks/61178) (1891). The 26 photographs have individual attribution, source and rights statements in [the photograph catalogue](india/photographs.js) and beside each illustration. Retain the original credits and applicable licence terms when reusing images.
- [Fonts and their licences](shared/fonts/) accompany the site. The title uses Source Serif 4. Old Standard TT sets the cities, waterways, scale and legend. The province capitals are drawn from the historical plates.

### Did the name survive transcription?

“Bad Forest” lost both a diacritic and part of its designation. The map now gives the display name “Bād Reserved Forest”. A search for “Bad Reserved Forest” can still find the landmark.

### Refresh India previews

The three README images live in `india/demo/` and are served at `/india/demo/`. After a visible change install the versions in `tools/requirements.txt`, install Chromium with `python3 -m playwright install chromium`, and install Inkscape and ImageMagick. Run `python3 tools/captures.py --refresh` from the repository root to update the screenshots and India’s icons. Review the results before committing them. Run `python3 tools/captures.py` to compare against the committed views without overwriting them. The script starts and stops its own static server.

## Deployment

Cloudflare watches this repository from its root. Pushes to `main` run `npm run build` and `npx wrangler deploy`. Other branches use `npm run build` and `npx wrangler preview` for isolated public previews. GitHub Actions runs the atlas and screenshot checks separately.

The production hostname is defined in `wrangler.jsonc`. To check a release locally, use Node 22 or newer and run `npm ci`, `npm test`, `npm run build` and `npx wrangler deploy --dry-run`. The build stages browser assets from `series/`, `shared/` and each registered volume in `public/`. Keep source, credentials and build tools outside those directories.
