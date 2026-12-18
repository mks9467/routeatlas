# RouteAtlas Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A personal, server-less flight route explorer for direct flights. It runs on a 3D globe and shows, for each route, which weekdays and months it flies, aircraft and times. It adds filters, nearby airports and a climate explorer, and refreshes itself on the 1st and 15th of each month on claude.ai and GitHub Pages.

**Architecture:** A Python pipeline (`pipeline/`) builds compact JSON into `web/data/` from:
- OurAirports
- Wikipedia destination tables (+ Wikidata codes)
- adsb.lol tracking archives (observed schedules)
- NASA POWER (climate)

`web/` is a static app (plain ES modules, vendored MapLibre 5.24.1 UMD) that reads only its own files. It ships unchanged as a claude.ai artifact and as a GitHub Pages site. GitHub Actions runs the refresh; a scheduled Claude task republishes the artifact.

**Tech Stack:** Python 3.12+ (stdlib urllib, mwparserfromhell 0.7.x, timezonefinder 9.x, PyYAML, pytest), Node 22 (`node --test`), Playwright (pre-installed), MapLibre GL JS 5.24.1, topojson-client 3.1.0, world-atlas 2.0.2, @fontsource fonts, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-18-routeatlas-design.md`

## Global Constraints

- Direct flights only. No connection search, no cabin-class filter, **no Kayak links**, no My Flights, no prices, no accounts, no ads, no analytics.
- Booking links: Google Flights, Skyscanner, the airline's own website. Nothing else.
- Runtime: the page loads only its own files (vendored libraries and fonts under `web/vendor/`). No `fetch` to other hosts, no remote images, no downloads, no geolocation (geolocation is allowed only as an extra on github.io), no service worker.
- Code is plain, unbundled, unminified ES modules. Vendored libraries are their published builds.
- URL hash is a plain `#name` (letters, digits, hyphens): `#airport-lhr`, `#route-lhr-jfk`, `#airline-ba`, `#country-gb`, `#climate`, `#updates`, `#credits`. Avoid reserved names (settings, sidebar, customize, upgrade, downloads, comment-*). Filters go in localStorage; on `*.github.io` they also go in the query string.
- Total file count in `web/` < 100. Each file < 32 MiB. First-load data ≤ ~4 MB gzipped; schedules and climate load lazily.
- Theme follows `data-theme` on `<html>` (claude.ai) or `prefers-color-scheme`. No in-app theme switch. Motion is off under `prefers-reduced-motion`.
- Units default from `navigator.language` (en-US → mi/°F/12h, else km/°C/24h), with toggles.
- Weekday and month of a flight come from its **local departure time at the origin airport**.
- Climate: average high = T2M + T2M_RANGE/2, average low = T2M − T2M_RANGE/2. Never use climatology T2M_MAX/T2M_MIN.
- Outgoing HTTP User-Agent: `RouteAtlasDataBuilder/0.1 (personal open-data route map)`. Honor `retry-after`. Never send the owner's details.
- Refresh cron: `17 3 1,15 * *` (UTC). Artifact sync task: 2nd and 16th.
- Licenses: code MIT. Data: Wikipedia-derived CC BY-SA 4.0, adsb.lol-derived ODbL 1.0. A credits view lists every source with its date.
- Style: modern and map-first. Floating translucent panels. Coral-red arcs. Deep teal-blue night globe / light-ocean day map. No navy+amber/neon, no purple gradients, no emoji icons.

## Data contract (`web/data/`, produced by the pipeline, read by the app)

- `airports.json`: array, one object per line:
  - Fields: `{"i":IATA,"c":ICAO,"n":name,"m":city,"cc":country,"ct":continent,"la":lat,"lo":lon,"tz":IANA,"el":elev_ft,"k":"large|medium|small","w":wikiTitle|null,"we":"YYYY-MM-DD"|null,"g":metroCode|null}`
  - Sorted by `i`. `la`/`lo` rounded to 4 dp.
- `countries.json`: `{"GB":{"n":"United Kingdom","ct":"EU"},...}`
- `airlines.json`: array of `{"id":id,"n":name,"iata":..|null,"icao":..|null,"cc":..|null,"al":"star|oneworld|skyteam"|null,"lc":0|1,"col":"#rrggbb","web":url|null,"p":parentId|null}`.
  - `id` is the IATA code, or `IATA+` for regional brands (e.g. `DL+` "Delta Connection"), or `~ICAO` when there's no IATA code.
- `routes.json`: array, one unordered airport pair per line, `a < b`:
  - Fields: `{"a":..,"b":..,"d":km,"t":[minAtoB,minBtoA],"to":[0|1,0|1],"s":[{"al":id,"f":flags,"bg":date|null,"en":date|null,"rs":date|null}]}`
  - `t` = duration in minutes. `to` = 1 where the time is observed rather than estimated.
  - `f` bits: 1 seasonal, 2 charter, 4 observed-only, 8 not-seen-recently, 16 one-sided.
- `schedules/NN.json` (NN = `00`–`31`, bucket = `crc32(origin) % 32`): `{origin:{dest:{carrierId|"*":Stats}}}`, directional. `Stats` fields:
  - `g`: 12 ints (Jan..Dec), each a 7-bit weekday mask (bit0 = Mon … bit6 = Sun)
  - `cd`: current-days mask
  - `fw`: flights per week
  - `dt`: up to 3 typical local departure times "HH:MM"
  - `ac`: `[[type,share],...]`, up to 3 aircraft types
  - `bt`: median block minutes
  - `ls`: last seen date
  - `wk`: sampled weeks with an observation
- `climate.json`: `{IATA:[hi,lo,precip_mm,cloud_pct] × 12 flattened to 48 numbers]}`. Temperatures 1 dp, the rest integers.
- `countries-50m.json`: world-atlas TopoJSON (copied).
- `meta.json`:
  - `{"version":"YYYY-MM-DD.N","built":ISO,"next":"YYYY-MM-DD","counts":{...},"sources":{name:{"date":..,"license":..,"url":..}},"schedule":{"from":date,"to":date,"weeks":n,"months":[1..12 sampled]}}`
- `changes.json`: `{"since":date|null,"added":[[a,b,al],...],"removed":[[a,b,al],...]}`, each list capped at 500.

## Review Focus

1. **Routes crossing the antimeridian** (SFO–NRT, LAX–SYD) must draw along the short great-circle path on globe and flat map, with no line across the whole map. Test in Task 13.
2. **Routes with no observed schedule data** (coverage gaps, brand-new routes) must say "No schedule data yet", never show an empty grid that reads as "never flies". Tests in Tasks 16 and 17.
3. **Search input variety:** lowercase codes, ICAO codes, accents ("Malaga" → AGP Málaga), city names with several airports. Test in Task 14.
4. **Wikipedia throttling or a partial fetch mid-refresh** must keep cached rows and previous data, never publish a shrunken dataset. Tests in Tasks 5 and 7.
5. **Departures near local midnight and across DST changes** must land on the right local weekday and month. Test in Task 10.

---

## Part A — Pipeline core

### Task 1: Pipeline scaffold, geo helpers, CI

**Files:**
- Create: `pipeline/pyproject.toml` (package `routeatlas_pipeline`; deps: mwparserfromhell>=0.7, timezonefinder>=9, PyYAML>=6; dev: pytest>=8)
- Create: `pipeline/routeatlas_pipeline/__init__.py`, `pipeline/routeatlas_pipeline/geo.py`
- Create: `pipeline/tests/test_geo.py`
- Create: `.gitignore`, `LICENSE` (MIT), `.github/workflows/ci.yml` (pytest + `node --test web/tests`)

**Interfaces:**
- Produces: `distance_km(lat1, lon1, lat2, lon2) -> float` (haversine, R = 6371.0088); `initial_bearing(lat1, lon1, lat2, lon2) -> float` (degrees 0–360); `estimate_block_minutes(lat1, lon1, lat2, lon2) -> int`.

- [ ] **Step 1: Write failing tests**

```python
def test_lhr_jfk_distance():
    assert abs(distance_km(51.4706, -0.4619, 40.6413, -73.7781) - 5540) < 25

def test_westbound_slower_than_eastbound():
    w = estimate_block_minutes(51.4706, -0.4619, 40.6413, -73.7781)
    e = estimate_block_minutes(40.6413, -73.7781, 51.4706, -0.4619)
    assert w > e and 440 <= w <= 520 and 390 <= e <= 450

def test_short_hop_has_floor():
    assert estimate_block_minutes(51.47, -0.46, 51.15, -0.18) >= 35
```

- [ ] **Step 2:** Run `cd pipeline && pip install -e .[dev] && pytest tests/test_geo.py -v`. Expected: FAIL (ImportError).
- [ ] **Step 3: Implement `geo.py`.**
  - Block-time model: `30 + airborne × (1 − 0.055 · sin(bearing) · w)`, where airborne = km / 800 × 60.
  - w = 1 for |mid-latitude| between 20° and 60°, tapering linearly to 0 at 0° and 80°.
  - Floor: 35 minutes.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit `pipeline web/tests .github .gitignore LICENSE`, message "pipeline scaffold, geo helpers, CI".

### Task 2: Polite HTTP client

**Files:**
- Create: `pipeline/routeatlas_pipeline/http.py`
- Test: `pipeline/tests/test_http.py` (local `http.server` on a thread)

**Interfaces:**
- Produces: `class Http(user_agent=UA, min_interval=1.0, max_tries=10)` with:
  - `get_json(url, params=None) -> Any`
  - `get_bytes(url, headers=None) -> bytes`
  - `open_stream(url, headers=None) -> BinaryIO`
- Also `class HttpError(Exception)` carrying `.status`, and constant `UA`.

- [ ] **Step 1: Write failing tests:**
  - `test_retries_after_429` (server answers 429 with `retry-after: 0` twice, then 200 JSON; `get_json` returns the JSON, and the server saw 3 calls with header `User-Agent == UA`)
  - `test_gives_up` (always 429; with `max_tries=3`, raises `HttpError` with `status == 429`)
  - `test_404_not_retried` (one call, then raises)
- [ ] **Step 2:** Run `pytest tests/test_http.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement with urllib.**
  - Retry on 429/502/503/504 and connection errors.
  - Wait `retry_after + 5·attempt` seconds (tests use a `sleep` hook so they run instantly).
  - Keep at least `min_interval` between requests.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "polite http client".

### Task 3: Airports from OurAirports

**Files:**
- Create: `pipeline/routeatlas_pipeline/airports.py`, `pipeline/curated/metros.yaml`
- Test: `pipeline/tests/test_airports.py`, `pipeline/tests/fixtures/ourairports_airports.csv`, `pipeline/tests/fixtures/ourairports_countries.csv`

**Interfaces:**
- Produces:
  - `@dataclass Airport(iata, icao, name, city, country, continent, lat, lon, elevation_ft, kind, scheduled, wiki_title, tz=None, metro=None)`
  - `download_ourairports(http, dest_dir) -> (Path, Path)`: from `https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/{airports,countries}.csv`
  - `load_airports(airports_csv, countries_csv) -> (dict[str, Airport], dict[str, dict])`
  - `select_airports(all_airports, route_codes: set[str]) -> dict[str, Airport]`
  - `assign_timezones(airports) -> None`
  - `load_metros(path) -> dict[str, list[str]]`
- Selection rules:
  - Keep IATA code AND (scheduled_service == "yes" OR code in route_codes).
  - Drop `closed`, `heliport` and `balloonport`.
  - `wiki_title` comes from the `wikipedia_link` URL.

- [ ] **Step 1: Write failing tests:**
  - `test_load_and_select`: the fixture holds LHR (scheduled), XXH (heliport, scheduled), CLS (closed), NOS (no IATA) and SMA (unscheduled but in route_codes). Assert the selected keys are `{"LHR","SMA"}` and `lhr.wiki_title == "Heathrow Airport"`.
  - `test_timezones`: LHR → "Europe/London", JFK → "America/New_York".
  - `test_metro`: `load_metros` gives "LON" containing "LHR" and "LGW".
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - csv.DictReader. Wiki title = unquoted last path part with `_` → space.
  - timezonefinder `TimezoneFinder(in_memory=True).timezone_at(lng, lat)`.
  - Metros: LON, NYC, PAR, TYO, CHI, WAS, MIL, ROM, MOW, SAO, BUE, STO, OSA, SEL, BJS, SHA, YTO, YMQ, RIO, IST, BKK, JKT, DXB(DXB, DWC), REK, OSL(OSL, TRF, RYG).
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "airports from OurAirports".

### Task 4: Wikipedia destination-table parser

**Files:**
- Create: `pipeline/routeatlas_pipeline/wikitables.py`
- Test: `pipeline/tests/test_wikitables.py`, fixtures `pipeline/tests/fixtures/wiki_{heathrow,faro,juneau}.txt` (real excerpts, CC BY-SA, noted in `pipeline/tests/fixtures/README.md`), `wiki_wikitable.txt` (synthetic)

**Interfaces:**
- Produces: `@dataclass DestRow(airline_link: str|None, airline_text: str, dest_link: str|None, dest_text: str, seasonal: bool, charter: bool, begins: str|None, ends: str|None, resumes: str|None)` and `parse_destinations(wikitext: str) -> list[DestRow]`.
- Dates are ISO `YYYY-MM-DD`; month-only dates become the 1st of the month.

- [ ] **Step 1: Write failing tests:**
  - `test_template_basic` (Juneau): includes `DestRow("Alaska Airlines", ..., "Ted Stevens Anchorage International Airport", "Anchorage", False, False, None, None, None)`, and Gustavus with `seasonal=True`.
  - `test_refs_stripped` (Heathrow): Aegean → "Athens International Airport". No row text contains "<ref" or "cite".
  - `test_seasonal_label_scope` (Faro): Air France → Paris–Charles de Gaulle has seasonal=True.
  - `test_nowrap_airline`: airline_text "Alaska Seaplanes" with `airline_link is None`.
  - `test_dated_annotations`: `"[[X Airport|X]] (begins 29 March 2027)"` → begins "2027-03-29". `"{{small|(ends 10 January 2027)}}"` → ends "2027-01-10". `"(resumes June 2027)"` → resumes "2027-06-01".
  - `test_seasonal_charter_label`: both flags set.
  - `test_cargo_section_excluded`: rows under a "Cargo" heading are not returned.
  - `test_wikitable_form`: the synthetic `{| class="wikitable"` with `||` cells is parsed the same way.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Locate the "Airlines and destinations" section and its "Passenger" subsection; stop at the next heading of the same level or at "Cargo".
  - Strip comments, `<ref…/>` and `<ref>…</ref>`, `{{cn}}`/`{{citation needed}}`.
  - Use mwparserfromhell for templates and links.
  - Within each destinations cell, walk the text in order, tracking the current label (`Seasonal:`, `Charter:`, `Seasonal charter:`).
  - Attach parenthesised annotations to the link immediately before them.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "wikipedia destination table parser".

### Task 5: Wikipedia fetcher (incremental) and Wikidata codes

**Files:**
- Create: `pipeline/routeatlas_pipeline/wikipedia.py`, `pipeline/routeatlas_pipeline/wikidata.py`
- Test: `pipeline/tests/test_wikipedia.py`, `pipeline/tests/test_wikidata.py` (fake `Http` object returning canned JSON)

**Interfaces:**
- Consumes: `Http`, `parse_destinations`.
- Produces from `wikipedia.py`:
  - `fetch_revisions(http, titles) -> dict[str, dict]`: maps requested title → `{"title": canonical, "revid": int, "ts": "YYYY-MM-DD"}`. 50 titles per call, with `redirects=1`; missing pages are omitted.
  - `fetch_wikitext(http, titles) -> dict[str, str]`: 20 per call.
  - `refresh_cache(http, cache: dict, titles) -> dict`: cache = `{canonical: {"revid", "ts", "rows": [DestRow as list]}}`. Refetches only titles whose revid changed. On `HttpError` it keeps the cached entry and records the title in `cache["_errors"]`.
- Produces from `wikidata.py`:
  - `lookup_titles(http, titles) -> dict[str, dict]`: `wbgetentities` with `sites=enwiki`, 50 per call, redirects followed.
  - Each result: `{"qid", "iata": [...], "icao": [...], "airline_iata": str|None, "airline_icao": str|None, "website": str|None}`, read from P238/P239 (airports), P229/P230 (airlines) and P856.

- [ ] **Step 1: Write failing tests:**
  - `test_batches_of_50`: 120 titles → 3 calls.
  - `test_redirects_mapped`: `"Paris Charles de Gaulle Airport"` maps to canonical `"Charles de Gaulle Airport"`.
  - `test_unchanged_revid_not_refetched`: the fake records no wikitext call.
  - `test_error_keeps_cache` (Review Focus 4): when `fetch_wikitext` raises `HttpError(429)`, the cached rows survive and `"_errors"` lists the title.
  - `test_wikidata_codes`: a canned entity with P238 `["LHR","LAP"]` → `iata[0] == "LHR"`; P229 "BA" → `airline_iata == "BA"`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement using `action=query&prop=revisions` (`rvprop=ids|timestamp`, or `content` with `rvslots=main`) and `formatversion=2`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "incremental wikipedia fetch, wikidata codes".

### Task 6: Airlines, curated data, route merge

**Files:**
- Create: `pipeline/routeatlas_pipeline/airlines.py`, `pipeline/routeatlas_pipeline/routes.py`
- Create: `pipeline/curated/alliances.yaml`, `pipeline/curated/lowcost.yaml`, `pipeline/curated/overrides.yaml`, `pipeline/curated/operators.yaml`
- Test: `pipeline/tests/test_routes.py`, `pipeline/tests/test_airlines.py`

**Interfaces:**
- Consumes: `DestRow`, Wikidata lookup results, `Airport`.
- Produces from `airlines.py`:
  - `@dataclass Airline(id, name, iata, icao, country, alliance, lowcost, website, wiki_title, color, parent)`
  - `build_airlines(airline_titles: dict[str, str|None], wd: dict, curated) -> (dict[str, Airline], Callable[[link, text], str|None])`: the airlines plus a resolver from (link, text) to airline id.
  - `color_for(id) -> "#rrggbb"` (deterministic HSL hash, saturation 55–70%, lightness 45–55%).
- Produces from `routes.py`:
  - `@dataclass CarrierInfo(flags: int, begins, ends, resumes, sides: set[str])`, `@dataclass Route(a, b, carriers: dict[str, CarrierInfo])`
  - `merge_routes(rows_by_airport: dict[str, list[DestRow]], resolve_airport, resolve_airline) -> (dict[tuple[str, str], Route], list[dict])`: returns the routes plus the unresolved rows.
  - Constants `SEASONAL=1, CHARTER=2, OBSERVED_ONLY=4, NOT_SEEN=8, ONE_SIDED=16`.
- Curated content:
  - `alliances.yaml`: members as of 2026-12-18, with ITA (AZ) in Star Alliance, Hawaiian (HA) in oneworld, Asiana (OZ) not in Star Alliance; checked against the official lists while building.
  - `operators.yaml`: regional operators → the brands they fly for, e.g. `SKW: [DL+, UA+, AA+, AS]`, `EDV: [DL+]`, `RPA: [UA+, AA+, DL+]`, `ENY: [AA+]`, `QXE: [AS]`, `JZA: [AC+]`.

- [ ] **Step 1: Write failing tests:**
  - `test_both_sides_merge`: LHR→JFK BA plus JFK→LHR BA gives one route `("JFK","LHR")` with `sides == {"LHR","JFK"}` and `f & ONE_SIDED == 0`.
  - `test_one_sided_flag`.
  - `test_seasonal_if_either_side`.
  - `test_dates_kept`: begins survives the merge.
  - `test_unresolved_reported`: an unknown destination link appears in the unresolved list with its airport and text.
  - `test_brand_resolution`: "Delta Connection" → `DL+` with parent `DL`.
  - `test_alliance_2026`: `AZ` is "star", `OZ` is None, `HA` is "oneworld".
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "airlines, curated data, route merge".

### Task 7: Dataset build, QA gate, CLI

**Files:**
- Create: `pipeline/routeatlas_pipeline/build.py`, `pipeline/routeatlas_pipeline/qa.py`, `pipeline/routeatlas_pipeline/cli.py`, `pipeline/routeatlas_pipeline/__main__.py`
- Test: `pipeline/tests/test_build.py`, `pipeline/tests/test_qa.py`

**Interfaces:**
- Consumes: everything above. Schedules and climate are optional inputs (Tasks 10 and 12).
- Produces:
  - `build_files(airports, countries, airlines, routes, schedules=None, climate=None, previous=None, now=None) -> dict[str, Any]`: maps relative path → data, matching the data contract.
  - `write_files(out_dir, files) -> None`: arrays written one record per line, keys sorted, deterministic.
  - `qa_check(files, previous) -> (report_md: str, ok: bool)`: fails if routes drop >10%, airports drop >5%, or schedule-covered routes drop >50% versus previous.
  - CLI `python -m routeatlas_pipeline <cmd>`, where cmd ∈ `airports | wiki | climate | adsb-day | aggregate | build`.
  - `build` reads the caches (`pipeline/cache/*.json`) and writes `web/data/` and `reports/qa-latest.md`. On QA failure it exits 2 and leaves the previous data untouched.

- [ ] **Step 1: Write failing tests:**
  - `test_contract_shapes`: routes rows have keys `a,b,d,t,to,s` with `a < b`.
  - `test_changes_diff`: previous has `(A,B,X)`, new has `(A,B,Y)` → added `[[A,B,Y]]`, removed `[[A,B,X]]`.
  - `test_qa_blocks_shrink` (Review Focus 4): 100 → 85 routes gives `ok is False`.
  - `test_write_is_deterministic`: writing twice gives identical bytes.
  - `test_next_refresh_date`: built 2026-12-18 → next "2027-01-01"; built 2027-01-03 → "2027-01-15".
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Real run.**
  1. `python -m routeatlas_pipeline airports && python -m routeatlas_pipeline wiki` (slow here because of throttling: run in the background and monitor).
  2. Then `build`.
  3. Read `reports/qa-latest.md`. Expect ≥ 3,000 airports and ≥ 25,000 routes.
  4. Spot-check that LHR–JFK includes BA, AA, VS and DL.
  5. Compare coverage once, locally, with the scraped dev dataset (never committed).
- [ ] **Step 6:** Commit code, caches, `web/data/` and the report, message "first real dataset".

## Part B — Observed schedules (adsb.lol)

### Task 8: Leg extraction (pure)

**Files:**
- Create: `pipeline/routeatlas_pipeline/adsb/__init__.py`, `adsb/airport_index.py`, `adsb/legs.py`
- Test: `pipeline/tests/test_legs.py` (synthetic trace dicts built by a helper in the test)

**Interfaces:**
- Produces:
  - `class AirportIndex(rows: list[tuple[iata, lat, lon, elev_ft]])` with `.nearest(lat, lon, max_km=10.0) -> tuple[str, float]|None` (1° grid buckets)
  - `@dataclass Leg(hex, callsign, operator, flight_no, dep, arr, off_ts, on_ts, actype, reg, partial_start, partial_end)`
  - `extract_legs(trace: dict, index: AirportIndex) -> list[Leg]`
  - `AIRLINE_CALLSIGN = re.compile(r"^([A-Z]{3})(\d{1,4}[A-Z]{0,2})$")`
- Algorithm:
  - Points are `trace["timestamp"] + p[0]`, with alt = `p[3]` (`"ground"` or ft) and flags = `p[6]`.
  - Start a new segment at flags & 2, or at a gap > 20 min while on the ground.
  - Within a segment, takeoff = first point with alt ≠ ground and alt < airport elev + 4,000 ft after a ground/low point, and landing = the mirror.
  - Match dep/arr with `index.nearest` at the last ground/low point before takeoff and the first after landing.
  - Starts airborne above 10,000 ft → `partial_start`; ends airborne above 10,000 ft → `partial_end`.
  - callsign = most common stripped `p[8]["flight"]` in the segment. Only airline-pattern callsigns are kept.

- [ ] **Step 1: Write failing tests:**
  - `test_single_leg` (ground at LHR → climb → cruise → descend → ground at JFK; callsign "BAW117") gives one Leg with dep "LHR", arr "JFK", operator "BAW", flight_no "117".
  - `test_two_legs_new_leg_flag`.
  - `test_partial_start`.
  - `test_non_airline_callsign_dropped` ("N123AB").
  - `test_landing_far_from_airport_gives_arr_none`.
  - `test_index_nearest`: within 10 km → code; 30 km away → None.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "adsb leg extraction".

### Task 9: Streaming day processor and dates

**Files:**
- Create: `pipeline/routeatlas_pipeline/adsb/stream.py`, `adsb/day.py`, `adsb/dates.py`
- Test: `pipeline/tests/test_day.py` (in-memory tar of 2 gz traces; local server serving split parts), `pipeline/tests/test_dates.py`

**Interfaces:**
- Consumes: `Http`, `extract_legs`, `AirportIndex`.
- Produces:
  - `release_candidates(day: date) -> list[str]`: base URLs, prod then staging, repo `globe_history_{year}` then `globe_history_{year+1}`. Asset `v{Y.m.d}-planes-readsb-{prod|staging}-0.tar.{aa,ab,ac…}`.
  - `open_day(http, day) -> BinaryIO`: concatenates the parts until a 404; raises if no candidate works.
  - `process_tar(fileobj, index, workers=4) -> list[Leg]`: `tarfile` mode `r|`, members `traces/*/trace_full_*.json`, process pool.
  - `write_legs(path, legs)` / `read_legs(path) -> list[Leg]` (CSV gz with header).
  - `backfill_dates(today, months=12) -> list[date]`: Mon–Sun of the 2nd full week of each of the previous 12 months.
  - `latest_week(today, lag_days=2) -> list[date]`: the most recent full Mon–Sun ending ≤ today − lag.

- [ ] **Step 1: Write failing tests:**
  - `test_process_tar_two_traces`: the airline trace gives 1 leg; the GA trace gives 0.
  - `test_parts_concatenated`: the server serves `.aa` and `.ab`, `.ac` → 404; the stream yields aa+ab bytes.
  - `test_backfill_dates`: for today 2026-12-18 there are 84 dates, all Mon–Sun runs; the first run is the 2nd full week of 2025-12, and the last is in 2026-11.
  - `test_latest_week`: 2026-12-18 (Fri) → 2026-12-07..2026-12-13.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement. Quick prefilter: skip members whose decompressed bytes don't match `"flight":"[A-Z]{3}\d`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Real run:** `python -m routeatlas_pipeline adsb-day --date 2026-12-16 --out /tmp/legs.csv.gz`.
  - Record the wall time and leg count in the commit message.
  - Check that BAW LHR→JFK legs exist.
- [ ] **Step 6:** Commit, message "streaming adsb day processor".

### Task 10: Aggregation into schedules

**Files:**
- Create: `pipeline/routeatlas_pipeline/adsb/aggregate.py`
- Test: `pipeline/tests/test_aggregate.py`

**Interfaces:**
- Consumes: `Leg`, `read_legs`, routes and airlines from Part A, `operators.yaml`, airport time zones.
- Produces:
  - `stitch(legs) -> list[Leg]`: join `partial_end` on day D with `partial_start` on D+1 for the same hex when the gap is < 3 h.
  - `infer_ends(legs) -> list[Leg]`: fill a missing dep/arr from the callsign's most common complete pair, needing ≥ 2 complete observations.
  - `aggregate(legs, sampled_days: list[date], tz: dict[str, str], routes, airlines, operators) -> (schedules: dict, route_flags: dict[tuple, dict[str, int]], observed_only: dict[tuple, set[str]], coverage: dict[str, float])`
- Rules:
  - Local departure date at the origin (zoneinfo) gives the weekday and month.
  - Sampled weeks are counted by `(iso-year, iso-week)` of the sampled days.
  - **Month grid:** a weekday is set in month M when observed in ≥ 50% of the sampled weeks falling in M (at least 1).
  - **Current days `cd`:** weekdays observed in ≥ 2 of the last 4 sampled weeks.
  - **`fw`:** flights in the last 4 sampled weeks ÷ 4 (1 dp).
  - **`dt`:** cluster local off-times within 20 min; keep clusters with ≥ 25% of flights, at most 3, sorted.
  - **`ac`:** type shares ≥ 10%, at most 3.
  - **`bt`:** median (on − off) in minutes + 20.
  - **Attribution:** operator ICAO → airline id (airlines' `icao`) or `operators.yaml` brands ∩ the carriers Wikipedia lists on that route.
    - Exactly one match → attribute to it.
    - No match, and the operator is a passenger airline seen on ≥ 3 dates across ≥ 2 weeks → `observed_only`.
    - Several matches → route-level `"*"` only.
  - **Not seen:** a Wikipedia carrier with no observation in the last 6 sampled weeks, while both airports have coverage ≥ 0.5 → `NOT_SEEN`.

- [ ] **Step 1: Write failing tests:**
  - `test_local_weekday_near_midnight` (Review Focus 5): JFK departure 2026-07-05T03:30Z, which is Sat 23:30 local → Saturday bit.
  - `test_dst_change` (Review Focus 5): LHR departures at 06:30 local on 2026-03-28 (GMT) and 2026-03-29 (BST) → Sat and Sun bits, `dt == ["06:30"]`.
  - `test_month_grid_threshold`: 2 sampled weeks in July, seen in 1 → set; 4 weeks, seen in 1 → not set.
  - `test_current_days`.
  - `test_dep_time_clusters`.
  - `test_aircraft_shares`.
  - `test_attribution_single_and_ambiguous` (SKW on a route listing only UA+ → UA+; listing UA+ and DL+ → "*" only).
  - `test_observed_only_thresholds`.
  - `test_not_seen_requires_coverage`.
  - `test_stitch_midnight`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement. Wire into `build`: schedules → `schedules/NN.json`; flags folded into route `f`; observed-only pairs added as routes with flag 4.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "schedule aggregation".

### Task 11: GitHub Actions — refresh, backfill, pages

**Files:**
- Create: `.github/workflows/refresh.yml`, `.github/workflows/backfill.yml`, `.github/workflows/pages.yml`
- Test: `pipeline/tests/test_workflows.py` (YAML loads; cron == "17 3 1,15 * *"; the jobs needed exist)

**Interfaces:**
- Consumes: CLI commands. A release tagged `legs-store` holds the `legs-YYYY-MM-DD.csv.gz` assets (`gh release upload --clobber`). Keep 400 days, deleting older ones.
- **`refresh.yml`** (schedule + `workflow_dispatch`):
  1. A `dates` job outputs `latest_week`.
  2. Matrix `adsb-day` (7 jobs, `max-parallel: 7`, `timeout-minutes: 60`) uploads the leg files.
  3. The `build` job downloads all `legs-store` assets and runs `airports`, `wiki`, `climate` and `build`, then commits `web/data`, `pipeline/cache` and `reports` to `main`.
  4. Finally it calls `pages.yml` (`workflow_call`).
- **`backfill.yml`** (`workflow_dispatch`, input `months` default 12): a `dates` job, then matrix `adsb-day` over `backfill_dates` (`max-parallel: 20`), then the `build` job as above.
- **`pages.yml`** (on push to `main` touching `web/**`, `workflow_call`, `workflow_dispatch`): `actions/upload-pages-artifact` of `web/`, then `actions/deploy-pages`. Permissions `pages: write`, `id-token: write`.
- Permissions `contents: write` where the workflow commits or uploads. `concurrency: refresh` for refresh and backfill.

- [ ] **Step 1:** Write the failing `test_workflows.py`.
- [ ] **Step 2:** Run it. Expected: FAIL.
- [ ] **Step 3:** Write the three workflows.
- [ ] **Step 4:** Run it. Expected: PASS.
- [ ] **Step 5:** Commit, message "refresh, backfill and pages workflows".

## Part C — Climate

### Task 12: NASA POWER climate

**Files:**
- Create: `pipeline/routeatlas_pipeline/climate.py`
- Test: `pipeline/tests/test_climate.py`, fixture `pipeline/tests/fixtures/power_lhr.json` (real response, T2M, T2M_RANGE, PRECTOTCORR, CLOUD_AMT)

**Interfaces:**
- Produces:
  - `fetch_point(http, lat, lon) -> dict`: `https://power.larc.nasa.gov/api/temporal/climatology/point?parameters=T2M,T2M_RANGE,PRECTOTCORR,CLOUD_AMT&community=AG&longitude=..&latitude=..&format=JSON`
  - `monthly(power_json, airport_elev_ft) -> list[list[float]]`: 12 × [hi, lo, precip_mm, cloud_pct]
  - `refresh_climate(http, cache, airports) -> cache`: fetches only missing codes; keeps going on errors and reports them.
- Lapse correction: `−0.0065 × (airport_elev_m − grid_elev_m)` °C, where grid elevation = `geometry.coordinates[2]`.

- [ ] **Step 1: Write failing tests:**
  - `test_london_july`: hi 23.0±0.3, lo 12.5±0.3 with the airport at grid elevation.
  - `test_lapse`: an airport 1,000 m above the grid cell → both temperatures 6.5 lower.
  - `test_precip_monthly`: Jan 2.2 mm/day → 68 mm.
  - `test_missing_codes_only`: a cached code is not refetched.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Real run:** `python -m routeatlas_pipeline climate` (background; about 1 request/1.5 s). Then `build`.
- [ ] **Step 6:** Commit, message "climate normals".

## Part D — Web app

### Task 13: App shell, vendor files, units and geo modules

**Files:**
- Create: `web/index.html`, `web/app.css`, `web/js/ui.js`, `web/js/units.js`, `web/js/geo.js`
- Vendor: `web/vendor/maplibre-gl.js` + `.css` (5.24.1), `web/vendor/topojson-client.min.js` (3.1.0), `web/vendor/fonts/*` (@fontsource Manrope and Space Grotesk woff2)
- Create: `scripts/vendor.sh` (fetches the above from registry.npmjs.org), `scripts/serve.sh` (`python3 -m http.server -d web`)
- Test: `web/tests/units.test.js`, `web/tests/geo.test.js`, `tests/e2e/smoke.spec.js` (Playwright)

**Interfaces:**
- Produces from `ui.js`: `esc(s)`, ``html`...` `` (tagged template that escapes values; `raw(s)` opts out), `$(sel, root)`, `on(root, event, selector, handler)`.
- Produces from `units.js`:
  - `defaultUnits(lang) -> {dist:"km"|"mi", temp:"C"|"F", h12:boolean}`
  - `fmtDist(km, u)`, `fmtDur(min)` ("7h 05m"), `fmtTemp(c, u)` ("23°")
  - `fmtTime("HH:MM", h12)` ("6:30 pm")
- Produces from `geo.js`: `haversineKm(lat1, lon1, lat2, lon2)`, `greatCircle(lon1, lat1, lon2, lat2, n=64) -> [[lon,lat]...]` with continuous longitudes (unwrapped across ±180).

- [ ] **Step 1: Write failing tests:**
  - `defaultUnits("en-US")` → mi/F/true; `"en-GB"` → km/C/false.
  - `fmtDur(425) === "7h 05m"`.
  - `fmtTime("18:30", true) === "6:30 pm"`.
  - `test antimeridian` (Review Focus 1): for `greatCircle(-122.38, 37.62, 140.39, 35.77)` (SFO→NRT), every consecutive longitude step is < 10°, and the path's max latitude is > 45.
  - Playwright smoke: the page title is "RouteAtlas" and there are no console errors.
- [ ] **Step 2:** Run `node --test web/tests` and `npx playwright test tests/e2e/smoke.spec.js --trace off`. Expected: FAIL.
- [ ] **Step 3:** Implement.
  - `index.html` puts the first words before the library scripts, shows a progress line (bytes received), and carries `<meta name="claude:search">`.
  - `app.css` holds the theme variables for light and dark.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "app shell, vendor, units, geo".

### Task 14: Data loading, search, nearby

**Files:**
- Create: `web/js/data.js`, `web/js/search.js`, `web/js/nearby.js`
- Test: `web/tests/search.test.js`, `web/tests/nearby.test.js`, `web/tests/data.test.js`, fixtures `web/tests/fixtures/` (small airports, airlines and routes JSON)

**Interfaces:**
- Produces from `data.js`:
  - `loadCore(fetchFn, onProgress) -> Promise<DB>`
  - DB = `{airports: Map<iata,A>, airlines: Map<id,L>, countries, routes: R[], byAirport: Map<iata, {dest, route, carriers}[]>, meta, changes}`
  - `destCount(db, iata)`, `loadSchedules(db, iata) -> Promise<obj>`, `loadClimate(db) -> Promise<obj>`
  - `routeBetween(db, a, b) -> R|null`
- Produces from `search.js`: `buildIndex(db, metros) -> Idx` and `search(idx, q, limit=8) -> [{type:"airport"|"metro"|"country", code, label, sub}]`.
- Produces from `nearby.js`:
  - `nearby(db, iata, radiusKm) -> [{iata, km}]`, sorted, excluding the airport itself
  - `area(db, iata, radiusKm) -> string[]`, including the airport itself

- [ ] **Step 1: Write failing tests:**
  - `search("lhr")[0].code === "LHR"`
  - `search("EGLL")[0].code === "LHR"`
  - `search("malaga")[0].code === "AGP"` (Review Focus 3)
  - `search("london")[0]` is metro "LON", and then LHR appears in the top 3
  - `search("heath")[0].code === "LHR"`
  - `nearby(db,"LHR",60)` includes LGW, LCY, LTN; `area` includes LHR
  - `data.test`: `byAirport.get("LHR")` includes JFK with carriers containing "BA"
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement.
  - Normalise text with NFD and strip diacritics.
  - Score order: exact code > prefix of name/city > token prefix > substring. Tie-break by destination count.
  - `loadCore` streams each fetch body to report bytes received.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "data loading, search, nearby".

### Task 15: Globe, animated arcs, day/night terminator

**Files:**
- Create: `web/js/terminator.js`, `web/js/globe.js`
- Test: `web/tests/terminator.test.js`, `tests/e2e/globe.spec.js`

**Interfaces:**
- Produces from `terminator.js`:
  - `subsolar(date) -> {lat, lon}`
  - `sunAltitude(date, lat, lon) -> degrees`
  - `nightCaps(date, steps=180) -> GeoJSON FeatureCollection`: 4 polygons for sun altitude < 0, −6, −12, −18°, each with property `band` 0–3
- Produces from `globe.js`: `createGlobe(el, db, opts) -> api`, where api has:
  - `{setAirports(fc), showRoutes(origin, dests:[{iata, color}]), highlight(a, b|null), setProjection("globe"|"mercator"), colorAirports(map|null), flyTo(iata), onClick(cb), onHover(cb), setReducedMotion(bool), destroy()}`
  - Layers: `land`, `borders`, `night-0..3`, `routes`, `routes-glow`, `airports`, `airport-labels`.
  - Animated dash offset runs on rAF and pauses when hidden or reduced motion is set.
  - The terminator updates every 60 s.
  - Exposes `window.__ra = {map, api}` for tests.

- [ ] **Step 1: Write failing tests:**
  - `subsolar(new Date("2026-06-21T12:00:00Z")).lat` within 23.44±0.1, and `.lon` within −0.4±1.5
  - `sunAltitude` at the subsolar point is > 89; at the antisolar point it is < −89
  - in `nightCaps`, band 0 contains the antisolar point and not the subsolar point
  - e2e: after load, `__ra.map.getLayer("airports")` exists; clicking LHR (via `api.showRoutes("LHR", …)`) leaves `routes` source features > 50
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Each night polygon is a spherical-cap ring of radius `90° − |threshold|` around the antisolar point. When the cap covers a pole, the ring is closed across that pole: sort points by longitude, add `[180, ±90]` and `[−180, ±90]`.
  - Routes use `greatCircle`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "globe, animated arcs, day/night".

### Task 16: Filters and schedule formatting

**Files:**
- Create: `web/js/filters.js`, `web/js/schedule.js`
- Test: `web/tests/filters.test.js`, `web/tests/schedule.test.js`

**Interfaces:**
- Produces from `filters.js`:
  - `defaultFilters()`: `{incl:[], excl:[], alliance:"any", countries:[], continents:[], dur:[0,1440], dist:[0,20000], days:[], months:[], aircraft:[], status:{year:true, seasonal:true, charter:true}, lowcost:"any", observedOnly:true, notSeen:true}`
  - `carrierPasses(db, route, carrier, dest, f, sched) -> bool`
  - `filterDestinations(db, origin, f, scheds) -> [{dest, route, carriers}]`
  - `serialize(f) -> string` / `parse(str) -> f`, for the query string on Pages.
- Produces from `schedule.js`:
  - `daysText(mask)`: 127 "Daily", 31 "Mon–Fri", 96 "Sat, Sun", 21 "Mon, Wed, Fri", 0 "—"
  - `monthsText(grid)`: all → "Year-round"; [Apr..Oct] → "Apr–Oct"; [Dec, Jan, Feb] → "Dec–Feb"
  - `operates(stats, weekday0to6|null, month1to12|null) -> boolean`
  - `noData(stats) -> boolean`
  - `gridCells(stats) -> {month, day, on}[]`

- [ ] **Step 1: Write failing tests:**
  - every `daysText` and `monthsText` value above
  - `noData(undefined) === true` (Review Focus 2)
  - a weekday filter of `[5]` (Sat) excludes a route whose `cd` lacks Sat but keeps one with no schedule data only when `days` is empty
  - the alliance filter "star" keeps LH and drops BA
  - `excl:["FR"]` drops FR-only routes
  - a duration range drops long-haul
  - the `months` filter uses `g`
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "filters and schedule formatting".

### Task 17: Views, router, layout

**Files:**
- Create: `web/js/router.js`, `web/js/main.js`, `web/js/views/{airport,route,airline,country,updates,credits,filterbar,searchbox}.js`
- Test: `web/tests/router.test.js`, `tests/e2e/views.spec.js`

**Interfaces:**
- Produces from `router.js`: `parse(hash) -> {view, a?, b?, id?}` and `toHash(state) -> string`. Routes: `#airport-lhr`, `#route-lhr-jfk`, `#airline-ba` (with `+` encoded as `-plus`), `#country-gb`, `#climate`, `#updates`, `#credits`.
- Each view: `render(el, ctx) -> void`, where ctx = `{db, globe, filters, units, go(state), setFilters(f)}`.
- **Airport view:**
  - header (code, name, city, local time, destination count)
  - "From here" list sortable by name / country / distance / duration / airlines / flights per week, each row with airline chips and a weekday strip
  - airlines with counts, countries served, longest/shortest, nearby airports (radius slider 25–300, default 100), climate mini chart, source line
- **Route view:**
  - per carrier: 12×7 grid (months × Mon–Sun) plus current days, times, aircraft, flights per week, duration, distance, seasonal/charter, begins/ends, last seen
  - "No schedule data yet" when `noData`
  - links: Google Flights `https://www.google.com/travel/flights?q=Flights%20from%20{A}%20to%20{B}`, Skyscanner `https://www.skyscanner.net/transport/flights/{a}/{b}/`, the airline website
  - when there's no direct flight: a message plus nonstop alternatives between nearby airports of A and B
- **Searchbox:** From and To fields with "include nearby" toggles and a radius.
- Layout: side panel ≥ 900 px; bottom sheet below that.

- [ ] **Step 1: Write failing tests:**
  - router round-trips for every route form, including `DL+`
  - e2e:
    - type "lhr" and choose it → the panel lists ≥ 50 destinations
    - open `#route-lhr-jfk` → shows "British Airways" and a 12×7 grid or "No schedule data yet"
    - set alliance "star" → the list shrinks and every row's chips are Star carriers
    - From "LCY", To "JFK" → "No direct flights" plus an alternative from LHR
    - phone viewport → the bottom sheet is visible and the map is visible
    - no console errors
    - screenshots saved to `tests/e2e/screens/`
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "views, router, layout".

### Task 18: Climate explorer

**Files:**
- Create: `web/js/climate.js`, `web/js/views/climate.js`
- Test: `web/tests/climate.test.js`, add to `tests/e2e/views.spec.js`

**Interfaces:**
- Produces from `climate.js`:
  - `monthOf(clim, iata, m) -> {hi, lo, pr, cl}|null`
  - `matches(rec, ranges) -> bool`, where ranges = `{hi:[min,max], lo:[..], pr:[..], cl:[..]}` and null means no limit
  - `color(metric, v) -> css`: temperature scale −10…40 °C, rain 0…300 mm, cloud 0…100
- Climate view:
  - month picker, metric picker, range sliders
  - scope "Worldwide" or "Nonstop from …"
  - colors the globe via `api.colorAirports`
  - sorted list; a click opens the airport

- [ ] **Step 1: Write failing tests:**
  - LHR July `hi` ≈ 23 from the fixture
  - `matches` honours each range
  - `color` is monotonic in hue for temperature
  - e2e: `#climate`, July, hi 25–35, scope "Nonstop from LHR" → list non-empty and every row's July hi in range
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "climate explorer".

### Task 19: Style, motion and performance pass

**Files:**
- Modify: `web/app.css`, `web/js/globe.js`, the views
- Test: `tests/e2e/perf.spec.js`

- [ ] **Step 1: Write failing perf/a11y tests:**
  - local load to first globe render < 4 s
  - IST selected (~300 arcs): rAF frame time p95 < 33 ms in headless Chromium
  - `prefers-reduced-motion` → no animation frames requested
  - every control reachable by Tab with a visible focus ring
- [ ] **Step 2:** Run the tests. Expected: FAIL or borderline.
- [ ] **Step 3:** Polish:
  - palette, type, panel translucency, hover states
  - light and dark checked with screenshots at 390×844 and 1440×900
  - lazy schedule and climate loads
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit, message "style and performance pass".

## Part E — Delivery

### Task 20: Real data, deploy, artifact, scheduled sync

**Files:**
- Modify: `README.md` (what it is, how updates work, credits, local run)
- Create: `docs/sync-artifact.md` (the exact instructions the scheduled Claude task follows)

- [ ] **Step 1:** Run `pytest` and `node --test` (all green), then `npx playwright test --trace off` (all green).
- [ ] **Step 2:** Push to `main`. Trigger `backfill.yml` (dispatch, or a pushed trigger file if dispatch is blocked). Watch it with `gh api repos/mks9467/routeatlas/actions/runs` until done, then pull the data commit.
- [ ] **Step 3:** Publish the claude.ai artifact from `web/` with `publish_files` (title "RouteAtlas", icon "globe") and record the slug in `docs/sync-artifact.md`.
- [ ] **Step 4:** Create a scheduled task: fresh session, cron `CRON_TZ=UTC 41 9 2,16 * *`, prompt = follow `docs/sync-artifact.md`, connector claude-artifacts.
- [ ] **Step 5:** Pages. If the repo is private on a free plan, tell the owner the one-line fix (make it public, or use a paid plan), then set Settings → Pages → Source: GitHub Actions. Re-run `pages.yml` and verify the URL loads.
- [ ] **Step 6:** Commit, message "delivery: docs, sync instructions", and push.
