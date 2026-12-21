# SpotterAI

Weather-aware truck-route comparison with a React frontend and a stateless Django REST API. Routing and weather logic lives in the independent `route_weather` package.

## Setup

Python 3.13+ and [uv](https://docs.astral.sh/uv/) are required. Run from the repository root:

```sh
cp .env.example .env
uv sync --all-packages
uv run --all-packages python backend/manage.py runserver
```

Set `MAPBOX_ACCESS_TOKEN` in `.env`. Public Open-Meteo access requires no key. No database setup or migrations are required. `backend` depends on the workspace's `route-weather` distribution; the logic package has no Django dependency. Both packages use the root `uv.lock`.

`load_dotenv()` does not override process environment variables. Set production configuration through the environment; the local `.env` is not deployed or committed.

## Endpoints

| Method | Path | Result |
|---|---|---|
| GET | `/health/` | Application liveness, without provider calls |
| GET | `/api/capabilities/` | Risk legend, units, intervals, forecast horizons, limits |
| POST | `/api/trips/` | Ranked routes, geometry, checkpoints, coverage, recommendation, warnings |
| POST | `/api/corridor/` | Selected-route corridor points and 49 hourly risk frames |

All endpoints are synchronous. There are no accounts, sessions, saved trips, background jobs, or polling.

### Trip request

```json
{
  "origin": "Chicago, IL",
  "destination": "Denver, CO",
  "departure_at": "2026-12-22T08:00:00-06:00",
  "load_lb": 40000,
  "interval_miles": 25
}
```

Replace the example departure with a current value. An offset is mandatory. Departures up to five minutes in the past are accepted for clock skew. The upper bound is the last hourly forecast slot in the 16-day UTC calendar window, not a rolling 384-hour guarantee. Arrival beyond available forecast coverage remains unavailable. Load is 0–150,000 lb; intervals are 10, 25, or 50 miles.

Response keys are `routes`, `recommended_route_id`, and `warnings`. Each route includes a response-local `id`, `rank`, distance/duration, severe/high miles, nullable `average_risk`, covered/uncovered miles, eligibility/recommendation flags, GeoJSON LineString geometry, and checkpoints. Checkpoints contain UTC `eta`, `[longitude, latitude]` location, distance in miles, wind mph, rain/snow inches per hour, and a risk code or `null`. Route IDs are not saved resources.

### Corridor request

```json
{
  "geometry": {"type": "LineString", "coordinates": [[-87.6324, 41.882], [-87.9, 43.04]]},
  "load_lb": 40000,
  "offset_km": 25,
  "spacing_km": 50
}
```

Use the selected route geometry. Trip responses simplify geometry at 50 m tolerance, increasing through 100, 200, 400, and 800 m when needed to target 3,000 coordinates. The target is soft; simplification stops at 800 m even if more points remain. Engine distances and checkpoints are unchanged. The corridor samples the supplied simplified geometry, and its input cap remains a safety net. Spacing is 25–100 km (default 50); offset is 0–50 km (default 25). Exactly three candidate lanes are sampled: centerline, left, and right. Zero offset collapses to the centerline. Points closer than half the spacing are deduplicated deterministically. Input is capped at 10,000 coordinates and output at 300 points. Oversized output is rejected with 400 before weather retrieval, never silently thinned.

The response includes `forecast_start_at`, `forecast_end_at`, `grid_spacing_km`, `points`, `frames`, and `warnings`. Point IDs match array indices. Each frame contains `hour`, UTC `timestamp`, and `risks` with exactly one entry per point. Hours 0–48 are inclusive. Missing weather is `null`, never `no_travel`. All frames are downloaded together; slider movement will not call a provider.

Corridor time starts at the current UTC forecast hour, independently of departure and checkpoint ETAs. Precipitation belongs to the hour ending at its timestamp; trip ETA 14:30 uses 15:00, and exact 15:00 uses 15:00. Wind uses the same hourly slot.

### Errors and partial results

```json
{"error":{"code":"invalid_input","message":"The request contains invalid values.","fields":{"load_lb":["Out of range."]}}}
```

- 400: invalid input or exceeded corridor limits.
- 502: required provider failure with no usable result.
- 504: provider timeout or request deadline exceeded.
- 200 with warnings: partial weather failure with usable requested-time data; coverage remains explicit.
- 200 with null weather: valid forecasts lack requested slots, without provider failure.

Optional route-probe failures, including 401/429, preserve accepted routes. Primary routing failures fail the request. Framework errors such as 404/405/415 and unexpected 500 responses use the same error envelope. Credentials and provider URLs containing credentials are never returned.

## Current calculation rules

| Risk | Wind mph | Rain in/hr | Snow in/hr |
|---|---|---|---|
| Low | <25 | <0.10 | <0.5 |
| Moderate | 25 to <35 | 0.10 to <0.25 | 0.5 to <1 |
| High | 35 to <45 | 0.25 to <0.50 | 1 to <2 |
| Severe | 45 to <55 | 0.50 through 1.00 | 2 through 3 |
| No Travel | ≥55 | >1.00 | >3 |

Worst weather factor wins. Wind ≥55 means No Travel; wind ≥45 with load >30,000 lb means No Travel; wind ≥35 with load >40,000 lb raises risk to at least Severe. Load overrides never lower risk.

Current ranking: Severe/No Travel miles, High miles, distance-weighted average risk, then duration. Missing weather contributes to uncovered miles and no risk score. Every checkpoint, including the zero-mile origin, needs weather for eligibility. No covered miles means a null average. Current eligibility does not exclude fully covered No Travel routes; the approved change to that policy is deferred to the engine-fix phase.

ETAs scale with distance and end at the provider's duration. They do not include rest stops or segment-specific traffic. Mapbox driving routes do not model truck dimensions or legal restrictions. Route discovery is bounded and does not guarantee three distinct useful paths.

## Configuration and resource limits

`.env.example` lists deployment-neutral settings and provider credentials. CORS defaults to no cross-origin allowance; `ALLOWED_HOSTS` defaults to local development hosts. No deployment URLs are embedded. `SECRET_KEY` should be supplied; without one this stateless app generates an ephemeral process key.

| Setting | Default |
|---|---|
| `REQUEST_BUDGET_SECONDS` | 25 |
| `PROVIDER_TIMEOUT_SECONDS` | 10, capped by remaining request time |
| `WEATHER_BATCH_SIZE` | 40 locations per HTTP request |
| `WEATHER_CONCURRENCY` | 4 concurrent multi-location batches per request |
| `WEATHER_CACHE_TTL` | 1800 seconds |
| `WEATHER_CACHE_SIZE` | 500 location/window entries |
| `ROUTE_PROBE_BUDGET` | 4 additional requests |
| `ROUTE_MAX_DETOUR` | 0.20 |
| `ROUTE_OVERLAP_THRESHOLD` | 0.80 |
| `ROUTE_PROXIMITY_M` | 1000 |
| `ROUTE_SAMPLE_COUNT` | 100 |
| `ROUTE_OFFSET_RATIO` | 0.02 |
| `ROUTE_MAX_OFFSET_M` | 50000 |

The API waits synchronously. Internally, cancellable HTTP I/O enforces provider deadlines and batches weather locations, rather than making one request per point. Optional probes stop when time is needed for weather. CPU loops check the deadline; response cleanup and transmission can add small overhead. No automatic provider retries or abandoned request threads.

The cache is best-effort and process-local. Lookup/update/eviction/clear are locked briefly; network calls occur outside the lock. One worker with four threads shares that cache; separate workers do not. Concurrent misses for the same location/window key share one in-flight fetch. Waiting happens outside the cache lock and respects each request deadline. Failed fetches release their keys so later requests can try again; no automatic retries are added. `route_weather.clear_cache()` clears completed entries for test isolation without cancelling active fetches.

Weather attribution: [Open-Meteo](https://open-meteo.com/) and its data providers under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The public API is noncommercial; review [terms](https://open-meteo.com/en/terms) before use. Returned unit metadata controls conversions. Rain includes showers, snowfall uses snow-depth units, and missing slots are not interpolated. Provider availability and longer-range forecast accuracy remain limitations.

## Verification

```sh
uv run --all-packages pytest
uv run --all-packages python backend/manage.py check
uvx ruff check --isolated --select E4,E7,E9,F route_weather backend
uvx ruff format --check route_weather backend
RUN_SERVER_TESTS=1 uv run --all-packages pytest backend/tests/test_server_concurrency.py -s
```

The normal suite mocks providers. The opt-in server suite starts local mock providers and a real Gunicorn process with one worker/four threads. Two normal requests finish together; staged slow-provider requests return 504 at the 25-second deadline with a one-second allowance for local transport/cleanup. No external API quota is used by these tests.

Live checks: Mapbox/Open-Meteo trip returned three fully covered Chicago–Denver routes in 17.47 seconds. After response simplification, the full Chicago–Denver corridor returned 65 points and 49 frames. Curl measured trip JSON at 72,462 bytes before gzip and 19,700 bytes transferred with gzip; corridor JSON measured 26,373 / 2,419 bytes. The earlier concurrent 504s were diagnosed and fixed as described below. The original Chicago–Denver geometry has 10,392 coordinates; response simplification now allows it to fit the corridor input cap without changing engine calculations. Those measurements cover the backend only.


### Concurrent trip diagnosis

Measured on 2026-12-21 with Chicago–Denver, 40,000 lb, 25-mile checkpoints, departure one hour ahead, and one Gunicorn worker with four threads. Cold runs start a fresh process; warm runs reuse its weather cache. Durations include the HTTP response and serialization. Live provider timings vary.

| Run | Before fixes (seconds) | After fixes (seconds) |
|---|---|---|
| Single, cold | 14.733 | 1.485 |
| Single, warm 1 | 13.350 | 0.631 |
| Single, warm 2 | 13.420 | 0.687 |
| Two concurrent, warm | 25.071 / 25.070, both 504 | 1.177 / 1.483, both 200 after route optimization |
| Two concurrent, cold | Not measured before route optimization | 2.668 / 2.751, both 200 |
| Four concurrent, cold | After route optimization alone: two 502s, one partial 200, one complete 200 | 4.313 / 4.074 / 4.082 / 4.336, all complete 200 |

The original failing pair spent 24.922 seconds each in routing, including 16.530 / 16.368 seconds in optional probes. Each routing call consumed approximately 12.5 thread CPU seconds. Geocoding took 0.085 / 0.091 seconds; cached weather took 0.006 / 0.001 seconds. Risk/ranking encountered the exhausted deadline immediately. Probe timings are included in routing, not additive.

The primary cause was exhaustive Python route-overlap distance calculations contending for CPU in one worker. A latitude sweep now filters irrelevant segments, longitude bounds prune remaining candidates, and distance checking stops at the first proximity match. The original distance metric, overlap threshold, samples, weights, and route acceptance policy are unchanged. The reverse overlap calculation is skipped when the first direction already proves distinctness.

A fresh-cache four-request test then exposed duplicate in-flight weather fetches and Open-Meteo 429s: four callers each requested the same 129 locations in four batches. Per-key in-flight sharing now reduces that to four total batches (40 / 40 / 40 / 9 locations); the other three callers share all 129 results. The final cold two/four runs returned three routes with no warnings for every request.

Provider checks: no Mapbox 429s were observed, and there is no retry loop. Weather was already batched. The cache lock was not held during network I/O, and the HTTP clients are per batch operation rather than shared across request threads; no shared connection-pool bottleneck was found. Only the demonstrated CPU and duplicate-fetch causes were changed.

Set `ROUTE_WEATHER_LOG_LEVEL=DEBUG` to emit correlated stage timings for geocode, routing, route probes, route comparisons, weather fetch, and risk/ranking, with wall time, thread CPU time, and outcome. Provider events record host, status, elapsed time, and location count; cache events record hits, owned misses, and shared misses. Logs omit URL paths, coordinates, query parameters, and credentials. The default level is WARNING.

Regression coverage compares optimized overlap to the original exhaustive calculation, including proximity boundaries, dateline and polar cases; verifies over 100-fold fewer precise-distance calls on dense routes; and checks four-way weather sharing, partial/total failures, key cleanup, deadline isolation, unlocked network I/O, and sanitized diagnostic logs. Existing Gunicorn tests continue to exercise successful concurrent requests and the 25-second deadline.


## Frontend development

Use Node.js 22.12+ (or a supported newer release). In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Keep Django running on `127.0.0.1:8000`. Vite proxies `/api/*` and `/health/*` locally. `VITE_API_BASE_URL` defaults to `""`; production sets it to the Railway origin unless Vercel rewrites `/api/*` and `/health/*` to Railway (Option A). This is configuration only; deployment remains a later phase. Copy `frontend/.env.example` when overriding configuration. Never put provider secrets in `VITE_` variables because they are public build-time values.

MapLibre GL JS is constrained to major 5 and the exact installed version is in `frontend/package-lock.json`. The default basemap is Carto Positron; `VITE_MAP_STYLE_URL` overrides its style URL.


The trip response renders routes and checkpoint ETAs before the selected route’s separate corridor request completes. All 49 forecast frames load together. The 0–48 hour slider updates the map locally without another request and does not change checkpoint ETAs or move the camera. Hollow samples mark unavailable weather rather than low risk. Returning to an already loaded route in the same trip reuses its forecast.

### Frontend checks

From `frontend/`:

```sh
npm run typecheck
npm run lint
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

If Chromium is already installed, set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to its executable instead. The Playwright suite serves the build with mocked API and basemap responses and covers map route selection, corridor reuse, and keyboard/drag slider behavior with 300 points and 49 frames. To smoke-test the live app, start Django and Vite, compare Chicago to Denver, click an alternate route on the map, and move the forecast slider from 0 to 48 in the browser. The forecast changes without additional API requests. Missing weather is shown as hollow points when the response contains it.

Local smoke check: Chicago to Denver returned three routes without warnings and 65 corridor points across 49 frames. Selecting an alternate route refreshed its corridor; moving the slider to +48h made no extra API requests. In one headless Chromium run with mocked responses, a drag across a 300-point forecast recorded 58 animation-frame intervals (16.7 ms median, 33.3 ms max). This is a local frame-pacing sample, not a production benchmark.
