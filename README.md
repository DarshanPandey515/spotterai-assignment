# SpotterAI backend

Stateless Django REST API for weather-aware truck-route comparison. Routing and weather logic lives in the independent `route_weather` package. Frontend, final engine-policy changes, and deployment are separate phases.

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

All endpoints are synchronous. There are no accounts, sessions, saved trips, background jobs, or polling. Gzip is negotiated with `Accept-Encoding: gzip`.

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

The cache is best-effort and process-local. Lookup/update/eviction/clear are locked briefly; network calls occur outside the lock. One worker with four threads shares that cache; separate workers do not. Concurrent cache misses may make duplicate requests. `route_weather.clear_cache()` supports test isolation.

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

Live checks: Mapbox/Open-Meteo trip returned three fully covered Chicago–Denver routes in 17.47 seconds. After response simplification, the full Chicago–Denver corridor returned 65 points and 49 frames. Curl measured trip JSON at 72,462 bytes before gzip and 19,700 bytes transferred with gzip; corridor JSON measured 26,373 / 2,419 bytes. Two concurrent live trips returned 504 at 25.043 seconds, within the request budget plus response overhead; controlled-provider tests cover concurrent success. The original Chicago–Denver geometry has 10,392 coordinates; response simplification now allows it to fit the corridor input cap without changing engine calculations. No frontend or deployment work is included.
