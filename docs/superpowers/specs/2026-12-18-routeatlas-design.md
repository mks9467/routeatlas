# RouteAtlas — design

Date: 2026-12-18. Status: approved by the owner ("go ahead with all these notes"). This document writes that approval down. Items marked **[builder's call]** are decisions I made that the owner didn't spell out.

## 1. Intent

A personal, free web tool that does what flightconnections.com does for **direct (nonstop) flights**. It also includes everything that site keeps behind its Premium paywall, apart from what the owner turned down, plus a few chosen extras. It's for the owner's own trip planning.

The owner's words, which set the scope:
- "No Kayak links."
- "No need for cabin classes."
- "Check every couple weeks for updates in airline routes and such."
- "For my own personal use."
- "Website with no server."
- "Use a modern style."
- Add the nearby airports feature.
- 3D globe with animated routes and live day/night shading.
- My Flights comes later, not now.
- Show when routes run: which days of the week and which months of the year.
- Climate explorer.
- Nothing for connections; direct flights only for now.
- Publish on claude.ai and on GitHub Pages.

## 2. Goals, non-goals, anti-goals

### Goals
1. A full-screen 3D globe (flat map optional) showing every airport with scheduled passenger service. Clicking an airport draws all of its nonstop routes as animated great-circle arcs, with live day/night shading.
2. Search by airport, city, IATA/ICAO code or country. From → To shows the direct flights between two airports, or two areas when nearby airports are included.
3. For every route, and every airline on it where the data allows, show:
   - **which days of the week** it operates
   - **which months of the year** it operates
   - typical departure times
   - aircraft types
   - distance and duration
   - seasonal/charter status and start/end dates
4. Premium-equivalent filters, all free: several airlines (include/exclude), alliance, country/continent, duration, distance, operates on weekday X, operates in month M, aircraft type, year-round/seasonal/charter, low-cost include/exclude. Combinable. Full screen, no ads, no login.
5. Nearby airports:
   - a radius setting that merges airports at either end of a search
   - a nearby-airports list on each airport page
   - "no direct flight here, but there is one from/to a nearby airport" suggestions
6. Climate explorer: pick a month and a metric (average high, average low, rainfall, cloudiness) and set ranges. The globe and a list show matching destinations, worldwide or only those reachable nonstop from a chosen airport. Each airport has a 12-month climate chart.
7. Airport, airline and country pages, as on flightconnections (see section 7).
8. Data refreshes automatically on the 1st and 15th of every month, on both claude.ai and GitHub Pages. The app shows when it was last updated and what changed.
9. Modern, map-first visual design that looks good in light and dark, on phone and desktop.

### Non-goals (for now)
- Connections and stopovers of any kind: 1/2/3-stop search, explore-anywhere, meet-in-the-middle, round-the-world builder.
- Cabin class filter.
- Kayak links.
- My Flights. Planned for later, so the design leaves room for it (section 12).
- Prices.
- Accounts, server, email alerts.
- Other extras from the first plan that the owner didn't pick:
  - loyalty-program filter
  - which side to sit on
  - records/stats pages
  - compare airports/airlines
  - command palette
  - puzzles and quiz
  - posters
  - cargo layer
  - live flights
  - CO₂ and rail alternatives
  - embeddable widget
  - offline mode

### Anti-goals (would make it a failure even if it "works")
- Showing invented or guessed schedule data as if it were fact. Anything approximate must say so, and anything unknown must say "no data".
- Copying FlightConnections' name, logo, colors or text.
- Any server or running cost.
- Tracking, analytics or ads.
- A globe that stutters, or a slow, heavy first load.

## 3. Constraints

- **claude.ai artifact rules:**
  - The page loads only its own files plus scripts from a few CDNs (cdnjs, jsdelivr, unpkg).
  - No fetches to other hosts, no remote images, no downloads, no geolocation, no service worker.
  - URLs carry only a plain `#name` (letters, digits, hyphens).
  - Files up to 32 MiB each; at most 256 files per publish call (so keep the file count well under 256).
  - Code stays as plain, readable modules, not bundled or minified.
- **GitHub Pages:**
  - On a free GitHub account it requires a **public** repo.
  - The site is reachable by anyone with the URL (it isn't advertised). Fine for personal use because the app holds no personal data.
- **Cost:** $0. GitHub Actions minutes are unlimited for public repos, which the tracking-data processing needs.
- **Data licensing:** credits page, and derived data released under the source licenses (Wikipedia CC BY-SA 4.0, adsb.lol ODbL 1.0). Other sources:
  - Wikidata: CC0
  - OurAirports: public domain
  - Natural Earth: public domain
  - NASA POWER: public domain, with acknowledgement requested
- **Privacy:** requests to outside services carry a generic app name, never the owner's details.

## 4. Approaches considered

1. **Static website, no server (chosen by the owner).**
   - A Python data pipeline builds compact data files on a schedule; the browser does everything else.
   - The same files run as the claude.ai artifact and on GitHub Pages.
   - Free, fast and private. No server-side alerts or sync, which the owner doesn't need.
2. **Full-stack (API + database + accounts).** Rejected: running cost and upkeep, and it can't run as an artifact.
3. **Native mobile apps.** Rejected: developer accounts and slower iteration. The website works on phones.

## 5. Data sources (verified 2026-12-18)

| What | Source | Notes |
|---|---|---|
| Airports | OurAirports CSVs (raw.githubusercontent.com/davidmegginson/ourairports-data) | Public domain, daily. Use airports with an IATA code and scheduled service. |
| Time zones | computed from coordinates (`timezonefinder`) | |
| Routes + airlines | Wikipedia "Airlines and destinations" tables on airport articles (MediaWiki API) | CC BY-SA. Include seasonal / charter / begins / ends / resumes notes. Passenger tables only. |
| Article → code mapping | Wikidata (IATA P238, ICAO P239 for airports; IATA P229, ICAO P230 for airlines), infobox fallback, manual overrides file | |
| Alliances | curated list (`pipeline/curated/alliances.yaml`), checked against the official member lists | Include 2026 changes: ITA → Star Alliance (Apr 2026), Hawaiian → oneworld (Apr 2026), Asiana left Star Alliance 16 Dec 2026, Philippine Airlines invited to oneworld (not yet a member). |
| Low-cost flag, airline colors | curated / generated | No logos (trademarks). |
| Days of week, months, times, aircraft, durations | adsb.lol daily global tracking archive (github.com/adsblol/globe_history_2025 and _2026, ODbL) | Each day is ~2–3.6 GB, released as 2 split tar parts. Contents: `./traces/xx/trace_full_<hex>.json` (gzipped JSON with aircraft type `t`, registration `r`, positions with altitude or `"ground"`, a "new leg" flag (bit 2) and callsigns in detail objects) plus 48 heatmap files. Spike result: the first 1.3 GB of 16 Dec 2026 held 11,331 traces, 5,063 with airline-style callsigns, parsed single-threaded in ~70 s including the download. About 20% of aircraft have no type in the archive. |
| Climate | NASA POWER climatology API (power.larc.nasa.gov), monthly averages per point, 2001–2025 | Public domain. Use `T2M` (mean) and `T2M_RANGE` (average daily range): average high = T2M + range/2, average low = T2M − range/2. Spike: London July 23.0/12.5 °C, Dubai July 40.2/31.2 °C, both realistic. **Don't use** climatology `T2M_MAX`/`T2M_MIN`: they're monthly extremes (London July "max" 34.9 °C). Also use `PRECTOTCORR` (mm/day, × days in month) and `CLOUD_AMT` (%). The response includes the grid-cell elevation, so apply a lapse-rate correction for the airport's height. |
| Basemap | Natural Earth country shapes (TopoJSON, e.g. the `world-atlas` npm package) | Bundled, so there are no tile servers. |
| QA only (never shipped) | Jonty/airline-route-data (scraped from flightsfrom.com; 4,038 airports, 59,291 one-way routes, 603 airlines) | Used once during development to measure Wikipedia coverage, then dropped. |

Network: this cloud session needs en.wikipedia.org, www.wikidata.org and power.larc.nasa.gov allowed. GitHub Actions runners have open internet.

## 6. Data pipeline (Python, `pipeline/`)

1. **Airports.** Load OurAirports. Keep airports with an IATA code that are `scheduled_service=yes` or appear in any route. Compute time zones. Map each airport to its Wikipedia article title through Wikidata/OurAirports.
2. **Wikipedia routes.**
   - Fetch airport articles in batches through the API, 20–50 titles per request, with a polite rate limit.
   - **Throttling:** Wikipedia throttles this cloud session's shared IP. Every first try got HTTP 429 with `retry-after: 10`; waiting and retrying worked. The fetcher must honor `retry-after` with growing backoff.
   - **Incremental refresh:** first ask only for each article's latest revision timestamp (cheap, 50 titles per call). Re-download only articles that changed since the last build, and cache the rest.
   - Expect the first full download from this session to be slow; GitHub Actions runners should do better.
   - Spike confirmed the table format on Heathrow, Faro and Juneau: `{{Airport destination list | [[Airline]] | [[Airport article|Display]], … <br />'''Seasonal:''' [[…]]` with `<ref>` citations to strip.
   - Parse the passenger "Airlines and destinations" section. This is usually the `{{Airport destination list}}` template or a wikitable.
   - Each row gives airline → destinations, with notes. Recognise "Seasonal:", "Charter:", "Seasonal charter:", and "begins/ends/resumes <date>" (including footnote forms).
   - Record the article's last-edit date.
   - Unparseable rows go to the QA report, never silently dropped.
3. **Code mapping.** Resolve airport and airline links to codes (Wikidata first, infobox fallback, `curated/overrides.yaml` last). Brands without their own codes (e.g. "Delta Connection", "United Express", "American Eagle") map to the parent brand plus their known operators.
4. **Merge.**
   - Combine both directions. A→B with airline X is the same route as B→A with X.
   - Confidence is "both pages", "one page" or "observed only" (see step 5).
   - The route record holds the carriers and, per carrier, the seasonal/charter flags and the start/end/resume dates.
5. **Observed schedules (adsb.lol).**
   - Stream each day's tar straight from GitHub releases into Python (`tarfile` mode `r|`), parsing traces in a process pool. Nothing is written to disk.
   - Use the prod release; fall back to staging if prod is missing or much smaller.
   - Keep traces with airline-style callsigns (`^[A-Z]{3}\d{1,4}[A-Z]?$`).
   - Split traces into legs using the new-leg flag plus ground/airborne transitions.
   - Find the departure/arrival airport as the nearest airport within ~10 km of the first/last low-altitude point.
   - Times: takeoff = first airborne point, landing = last airborne point.
   - Stitch legs that cross midnight UTC, using partial legs from adjacent days.
   - Infer a missing end from that callsign's usual complete pair when one end is out of coverage.
   - Daily output: compact leg records (date, callsign, operator ICAO, flight number, dep, arr, off time UTC, on time UTC, aircraft type). Stored as compressed files outside git history **[builder's call: release assets or a data branch]**.
   - **Sampling:** a one-time backfill of one full Mon–Sun week in each of the last 12 months (84 days, ~280 GB streamed). After that, each refresh processes the most recent complete Mon–Sun week, so each month ends up with about 2 sampled weeks. Keep a rolling 12 months.
   - **Aggregation** per route and per route+carrier:
     - a 12×7 grid: months (by local departure date at the origin) × weekdays, marked where flights were observed
     - "current days" from the last ~4 sampled weeks
     - typical local departure times (clustered, top 1–3)
     - aircraft types with share
     - median block time
     - average flights per week
     - last observed date
     - number of sampled weeks
   - **Matching operators to Wikipedia carriers:** operator ICAO → airline (Wikidata). Regional operators (SkyWest, Endeavor, Republic, Envoy, Horizon, etc.) get attributed to whichever partner brand Wikipedia lists on that route. If that's ambiguous, the data stays route-level only.
   - **Extra flags:**
     - "Observed only": seen on ≥3 dates across ≥2 sampled weeks by a passenger airline, but missing from Wikipedia. Shown as a route, marked.
     - "Not seen recently": on Wikipedia, both airports have good coverage, but the route wasn't observed in the last ~6 sampled weeks. Shown with a soft warning, never removed.
     - Per-airport coverage score. Low-coverage airports never get "not seen recently".
6. **Airlines.** Name, IATA/ICAO, country, alliance, low-cost flag, website (Wikidata P856, used for booking links), generated color.
7. **Climate.**
   - NASA POWER climatology per airport: monthly average high and low (from T2M ± T2M_RANGE/2), mean temperature, precipitation (mm/month), cloud amount %.
   - Apply the lapse-rate correction (−6.5 °C/km × (airport elevation − grid-cell elevation)) where the cell elevation is known.
   - Fetch only for airports not already cached. Climate doesn't change between refreshes.
8. **Computed fields.** Great-circle distance, estimated duration (distance model with an east/west correction) used only when there's no observed median, and time-zone difference.
9. **QA gate.**
   - Write a report: counts, unmatched names, one-sided routes, stale airport articles, coverage, and changes since the last build.
   - **Fail the build** (keep the previous data live) if routes drop >10%, airports drop >5%, or the schedule match rate collapses.
10. **Output** to `data/` as JSON, compact and one record per line where it's large:
    - airports
    - airlines
    - routes
    - schedules (lazy-loaded, bucketed into a few dozen files)
    - climate
    - countries TopoJSON
    - `meta.json` (build date, source dates, counts, credits)
    - `changes.json` (routes added/removed since the previous build)
    - Target: first-load data ≤ ~4 MB gzipped; schedules and climate load on demand; total file count < ~100.

## 7. The app (`web/`)

**Tech:**
- Plain JavaScript ES modules, no build step.
- MapLibre GL JS v5.x UMD (globe projection), pinned to an exact version at least two weeks old, from a CDN. **[builder's call]** v6 is ESM-only, and its cross-origin worker would need vendoring.
- A small UI layer: Preact+htm UMD if their builds suit, otherwise plain DOM helpers **[builder's call]**.
- Home-made airport search over ~4k airports: prefix + fuzzy on code, name, city and country, plus city groups such as "London – all airports".

**Globe and map:**
- 3D globe by default; a flat map toggle.
- Natural Earth land/country shapes, with an atmosphere/halo.
- Airport dots sized by destination count. Labels appear by importance as you zoom.
- **Live day/night shading:** terminator and twilight bands computed from the current UTC time, updated every minute.
- **Animated routes:** great-circle arcs with flowing dash or "comet" animation for the selected airport's routes. A highlighted arc follows the hovered row. Motion is off under `prefers-reduced-motion`.
- Must stay smooth (~60 fps) with ~400 animated arcs.

**Views** (each addressable):
- **Airport:**
  - nonstop destinations list, sortable by name, country, distance, duration, number of airlines, or "flights per week"
  - each row has airline chips and a compact weekday strip
  - airlines here with route counts
  - countries served
  - longest and shortest route
  - nearby airports
  - local time
  - 12-month climate chart
  - data source with last-edit date and a link to the Wikipedia article for corrections
- **Route (From → To, direct only):** per airline:
  - **12×7 months × weekdays grid**
  - current operating days
  - typical departure times
  - aircraft types
  - flights per week
  - median duration
  - distance
  - seasonal/charter status and begins/ends dates
  - "last observed"

  Also on the route view:
  - booking links: Google Flights, Skyscanner and the airline's own site. **No Kayak.** **[builder's call]** The owner only excluded Kayak.
  - if there's no direct flight: say so plainly and suggest nonstops between nearby airports
- **Airline:** route map, top airports (hubs), destinations, countries, alliance, aircraft types observed.
- **Country:** airports in the country, and destinations reachable nonstop from it.
- **Climate explorer:**
  - month and metric pickers, plus range sliders
  - scope: worldwide or "nonstop from [airport]"
  - globe dots colored by the metric
  - sorted list
  - click through to the airport

**Filters** (combinable, persisted locally; on Pages also in the URL):
- airlines include/exclude (any number)
- alliance
- destination country/continent
- duration range
- distance range
- operates on weekday(s)
- operates in month(s)
- aircraft type/family
- year-round / seasonal / charter
- low-cost include/exclude
- show/hide "observed only" and "not seen recently"

**Nearby airports:**
- A radius control (25–300 km, default 100 km **[builder's call]**) for "include nearby airports" on the From and To sides.
- Results label which airport each flight uses.
- On Pages only, an optional "near me" button that uses browser location. The artifact blocks location.

**Updates panel:** "Data updated <date>", the next scheduled update, and the routes added and removed since the previous update.

**Units:** km/mi, °C/°F, 12/24 h. Defaults come from the browser locale, with toggles **[builder's call]**.

**Theme:** follows claude.ai's `data-theme` or the system setting, with no in-app theme switch.

**Style:**
- Modern and map-first.
- Floating, slightly translucent panels with rounded corners.
- Crisp sans-serif type, with airport codes in a distinctive weight.
- Coral-red route arcs on a deep teal-blue night globe or a light-ocean day map.
- Side panel on desktop; draggable bottom sheet on phones.
- Exact palette and fonts are **[builder's call]**, within the artifact design rules (no navy+amber/neon, no purple gradients).

**URLs:**
- On claude.ai: `#airport-lhr`, `#route-lhr-jfk`, `#airline-ba`, `#country-gb`, `#climate`.
- On Pages: the same plus query parameters for filters.

**Credits page:** sources, licenses and data dates.

## 8. Automation

- **`refresh.yml`** (GitHub Actions; cron at 03:17 UTC on the 1st and 15th, plus manual):
  1. Airports, Wikipedia and Wikidata.
  2. The latest complete week of tracking data (matrix of 7 day-jobs).
  3. Aggregate.
  4. Climate for new airports.
  5. Build `data/` and run the QA gate.
  6. Commit the data and deploy Pages.
- **`backfill.yml`** (manual, once): 12 months × 1 week of tracking data, as day-jobs in parallel.
- **`ci.yml`**: tests on every push.
- **claude.ai sync:** a scheduled Claude task on the 2nd and 16th starts a fresh session. It clones the repo, compares the data version with the live artifact, and republishes the artifact's files if they differ. It needs the claude-artifacts connector granted to the task. If the task fails, the fallback is asking Claude to republish.

## 9. Testing

- **Pipeline (pytest):**
  - Wikipedia table parsing against saved fixtures of real articles (template and wikitable forms, footnotes, seasonal/charter/dated notes).
  - Code mapping and overrides.
  - Route merging and confidence.
  - Leg extraction from saved trace fixtures (normal legs, multi-leg days, midnight crossing, out-of-coverage end, ground-only).
  - Grid aggregation and local-weekday conversion across time zones and DST.
  - Climate correction.
  - QA gate thresholds.
- **App (node:test):** filters, search ranking, nearby-airport merge, terminator math, schedule grid rendering, unit conversion.
- **Browser (Playwright, headless Chromium):**
  - loads, globe renders, search LHR, open LHR→JFK route grid
  - apply filters
  - nearby toggle
  - climate explorer
  - phone and desktop screenshots
  - no console errors
- **Spot checks** against a handful of known real schedules: e.g. a daily trunk route, a 3×/week route, a summer-seasonal route.

## 10. Delivery

1. A GitHub repo (owner creates it through the form; **public** so free Pages works).
2. GitHub Pages site, deployed by Actions.
3. A private claude.ai artifact built from the same `web/` + `data/` files, kept in sync by the scheduled task.

The owner can share or install the artifact from claude.ai.

## 11. Risks and mitigations

- **Wikipedia table variety:** fixtures, overrides, a QA list of unparsed rows; corrections happen upstream on Wikipedia.
- **Wikipedia rate limits** (HTTP 429 on shared cloud IPs):
  - `retry-after`-aware backoff
  - incremental fetching (revision timestamps first)
  - an article cache kept between runs
  - the refresh keeps the previous data if fetching can't finish
  - if runners get blocked too, fall back to the twice-monthly Wikipedia XML dumps (dumps.wikimedia.org multistream, range requests for just the airport pages)
- **Tracking coverage gaps** (parts of Africa, Asia, South America, oceans): coverage-aware flags, callsign-based end inference, and "no schedule data" shown instead of guesses.
- **Regional operators flying for several brands:** route-level grids when attribution is ambiguous.
- **Archive size and availability:** sampling, streaming (no disk), retries and staging fallback. If the archive disappears, schedules age gracefully with "last observed" dates.
- **Artifact sync depends on the scheduled task:** manual fallback.
- **Public Pages URL:** contains no personal data. My Flights (later) will store data only in the browser.

## 12. Later (designed for, not built)

- My Flights: browser-local storage, its own view and data model. The current layout leaves a panel slot for it.
- Connection search: the route data and worker architecture allow it.
- Any of the unpicked extras in the non-goals list.

## 13. Left to the builder

- Library versions within the constraints.
- Data file formats and bucketing.
- Exact thresholds (airport-match distance, observation counts, "current days" window).
- Leg-detection details.
- Palette and fonts.
- Animation technique.
- Panel layout details.
- Default radius and units.
- Repo layout.
- Where daily leg files are stored.
