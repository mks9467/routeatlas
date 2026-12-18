# RouteAtlas

A personal, free flight route explorer for **direct flights**, on a 3D globe.

- Pick any airport to see every nonstop route as animated arcs, with live day/night shading.
- Airport dots are all one size; their colour shows how many nonstop destinations each airport has: teal 1–9, blue 10–49, violet 50–149, plum (pink in the dark theme) 150+.
- For each route and airline you get:
  - **which weekdays and which months it flies**
  - typical departure times, aircraft and flight time
  - seasonal and charter notes, start and end dates
- Filters: airlines (show only or hide), alliance, destination country or region, flight time, distance, weekdays, months, aircraft, year-round/seasonal/charter, low-cost.
  With no airport picked, the globe draws every route the filters let through: pick one airline or an alliance to see its whole network.
- Nearby airports: widen either end of a search to airports within a radius. When there's no direct flight, you get the nonstop options between nearby airports.
- Climate explorer: find places with the weather you want in a given month, worldwide or among nonstop destinations.
- Airport, airline and country pages, a "What changed" list, and a credits page.

Everything runs in the browser from static files. There's no server, no account and no tracking.

## Where it runs

- **claude.ai**: a private artifact. A scheduled Claude task republishes it on the 2nd and 16th of each month (see `docs/sync-artifact.md`).
- **GitHub Pages**: deployed by the `Refresh data` workflow. On a free GitHub plan, Pages only works for **public** repositories. To turn it on: Settings → Pages → Source: **GitHub Actions**.

## How the data stays fresh

The **Refresh data** workflow runs at 03:17 UTC on the **1st and 15th** of every month (`.github/workflows/refresh.yml`):

1. **Wikipedia**: 8 parallel jobs re-read the "Airlines and destinations" tables of the ~4,000 airport articles. Only articles that changed are downloaded; Wikipedia rate-limits each IP. Wikidata supplies airport and airline codes.
2. **Observed schedules**:
   - The most recent full week of the [adsb.lol](https://www.adsb.lol/) global aircraft-tracking archive is turned into flight legs (one job per day). The legs are stored on the `legs-store` release.
   - Together with one sample week per month from the past year, they give the weekday × month grids.
   - The first year was filled once by the `Backfill schedules` workflow.
3. **Climate**: NASA POWER monthly normals, fetched once per airport.
4. **Build and quality gate**:
   - `python -m routeatlas_pipeline build` writes `web/data/`.
   - If routes drop by more than 10%, airports by more than 5%, or schedule coverage by more than half, the build stops and the previous data stays live (`reports/qa-latest.md`).
5. The new data is committed and the site deployed.

## Run it locally

```bash
./scripts/serve.sh          # then open http://localhost:8000
```

Rebuild the data yourself:

```bash
cd pipeline
pip install -e '.[dev]'
python -m routeatlas_pipeline airports
python -m routeatlas_pipeline wiki            # slow: Wikipedia rate-limits per IP
python -m routeatlas_pipeline climate
python -m routeatlas_pipeline adsb-day --date 2026-12-16 --out work/legs/legs-2026-12-16.csv.gz
python -m routeatlas_pipeline aggregate --legs work/legs
python -m routeatlas_pipeline build
```

Run the tests:

```bash
cd pipeline && pytest -q
cd .. && node --test web/tests/*.test.js
NODE_PATH=$(npm root -g) node --test --test-concurrency=1 tests/e2e/*.test.js   # needs Playwright
```

## Layout

- `pipeline/`: Python data pipeline. The `curated/` folder holds alliances as of December 2026, low-cost carriers, regional brands, regional operators and metro areas.
- `web/`: the app, as plain ES modules. Includes vendored MapLibre GL JS 5.24.1, topojson-client, fonts and map glyphs, plus the generated `web/data/`.
- `docs/superpowers/`: the design and the implementation plan.

## Sources and licences

Code: MIT. Data:
- Routes are derived from Wikipedia (CC BY-SA 4.0).
- Schedules are derived from adsb.lol (ODbL 1.0).
- Airports come from OurAirports (public domain).
- Codes come from Wikidata (CC0).
- Climate comes from NASA POWER (public domain).
- Country shapes come from Natural Earth (public domain).
- Fonts are under the SIL OFL.

The in-app Credits page lists each source with its date.

Accuracy notes:
- Route lists are only as current as Wikipedia.
- Weekdays and months come from flights actually observed in sample weeks. Regions with little tracking coverage can show "No schedule data yet".
