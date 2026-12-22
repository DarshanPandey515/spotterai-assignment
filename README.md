# SpotterAI

**Weather-aware truck route comparison.** Compare routes, inspect checkpoint weather, and explore a 48-hour forecast on the map.

[Quick start](#quick-start) · [How it works](#how-it-works) · [API](#api) · [Deployment](#deployment) · [Configuration](#configuration) · [Tests](#tests)

![Chicago-to-Denver route comparison with checkpoint weather and forecast slider](docs/preview.png)

## What you can do

| Compare | Inspect | Explore |
|---|---|---|
| Up to 3 distinct routes | Checkpoint ETA, wind, rain, snow, and risk | 0–48 hour forecast slider |
| Travel time, risky miles, and coverage | Click routes and checkpoints on the map | Switch routes without resetting the map |
| Load-aware risk ranking | Sample every 10, 25, or 50 miles | Cached frames; no requests while dragging |

## Quick start

**Requires:** Python 3.13+, [uv](https://docs.astral.sh/uv/), Node.js 22.12+, and a Mapbox token.

### 1. Install and configure

```sh
git clone https://github.com/DarshanPandey515/spotterai-assignment.git
cd spotterai-assignment
cp .env.example .env
uv sync --all-packages
```

In `.env`, set `MAPBOX_ACCESS_TOKEN` and a random `SECRET_KEY`.

### 2. Start the backend

From the repository root:

```sh
uv run --all-packages python backend/manage.py runserver 127.0.0.1:8000
```

### 3. Start the frontend

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

`frontend/.env.local` is optional: the API proxy and CARTO basemap work with the defaults. Copy `frontend/.env.example` only when overriding them.

Open **[localhost:5173](http://localhost:5173)**. No database setup or migrations needed.

**Try:** Chicago, IL → Denver, CO · future departure · 40,000 lb · 25-mile sampling. Select a route, then move the forecast slider.

## How it works

```mermaid
flowchart LR
    UI[React + MapLibre] --> API[Django API]
    API --> Engine[Route and weather engine]
    Engine --> Mapbox[Mapbox routes]
    Engine --> Weather[Open-Meteo forecasts]
```

| Layer | Stack / responsibility |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Map | MapLibre GL JS, CARTO Positron; categorical weather halos |
| Backend | Django REST Framework; synchronous, stateless requests |
| Engine | Route sampling, batched forecasts, risk classification, ranking |
| Providers | Mapbox geocoding/directions; Open-Meteo weather |

**Recommendation order:** fewest Severe miles → fewest High miles → lowest distance-weighted risk → shortest duration.

**Missing weather or any No Travel checkpoint disqualifies a recommendation**, including at the origin. Partial results remain visible with coverage and warnings.

<details>
<summary><strong>Risk thresholds and ranking details</strong></summary>

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind (mph) | <25 | 25 to <35 | 35 to <45 | 45 to <55 | ≥55 |
| Rain (in/hr) | <0.10 | 0.10 to <0.25 | 0.25 to <0.50 | 0.50 to 1.00 inclusive | >1.00 |
| Snow (in/hr) | <0.5 | 0.5 to <1.0 | 1.0 to <2.0 | 2.0 to 3.0 inclusive | >3.0 |

- The worst weather category sets the base risk.
- Wind ≥55 mph: **No Travel** at any load.
- Wind ≥45 mph and load >30,000 lb: **No Travel**.
- Wind ≥35 mph and load >40,000 lb: at least **Severe**.
- Load rules only increase risk. Exact rain 1.00 and snow 3.0 remain Severe.
- Each checkpoint's risk applies to the segment ending there. No Travel miles count as Severe; High miles are separate.
- Average risk is weighted by covered distance. Missing segments add uncovered miles, not a risk score.
- Eligible routes rank first. The first eligible route is recommended; none eligible means no recommendation.

Routes with No Travel checkpoints remain visible but are ineligible for recommendation. Severe routes remain eligible when every checkpoint has weather. If all routes are ineligible, no route is recommended.

</details>

<details>
<summary><strong>Sampling, caching, and failure handling</strong></summary>

| Concern | Behavior |
|---|---|
| Checkpoints | Interpolated along geometry, scaled to provider distance; origin and destination always included |
| ETAs | Proportional to distance; destination uses the provider's full duration |
| Forecast hour | UTC hour ending at or after ETA: 14:30 → 15:00; 15:00 → 15:00 |
| Missing hour | Remains unavailable; never replaced by a nearby forecast |
| Route discovery | Bounded probes, overlap and detour checks; fewer routes are allowed |
| Weather requests | Batched locations; process-local cache and shared in-flight fetches |
| Corridor | Loads separately after routes; points once, 49 hourly risk frames |
| Slider | Updates the corridor GeoJSON source locally; preserves map and camera |
| Missing overlay data | Hollow circles; colored halos show risk categories, not density |
| Partial provider failure | Usable results plus warnings; failed optional probes preserve accepted routes |
| Complete failure | API error; deadline failures return 504 |
| Corridor failure | Routes stay visible; corridor can be retried separately |

Caches are not shared across server processes. Returning to a loaded route within the same trip reuses its corridor forecast.

</details>

## API

Local backend: `http://127.0.0.1:8000`. POST requests use `Content-Type: application/json`.

| Method | Endpoint | Returns |
|---|---|---|
| GET | `/health/` | `{"status": "ok"}` |
| GET | `/api/capabilities/` | Risk legend, units, sampling options, forecast horizons, and input limits |
| POST | `/api/trips/` | Ranked routes, geometry, weather checkpoints, coverage, `recommended_route_id`, and warnings |
| POST | `/api/corridor/` | Sample points, forecast boundaries, 49 hourly risk frames, and warnings |

<details>
<summary><strong>Request bodies and response conventions</strong></summary>

**Trip:** supply a timezone-aware departure within the forecast window.

```json
{
  "origin": "Chicago, IL",
  "destination": "Denver, CO",
  "departure_at": "<future ISO 8601 timestamp with Z or UTC offset>",
  "load_lb": 40000,
  "interval_miles": 25
}
```

**Corridor:** send the selected route's `geometry` from the trip response, plus `load_lb`. Optional `spacing_km` defaults to 50 (range 25–100); `offset_km` defaults to 25 (range 0–50).

- Coordinates use `[longitude, latitude]`; response timestamps use UTC.
- Each frame contains `hour`, `timestamp`, and a `risks` array matching the order of `points`.
- Missing weather uses `null`; `recommended_route_id` is `null` when no route qualifies.
- Usable partial results return 200 with `warnings: [{"code": "...", "message": "..."}]`.
- Errors use `{"error": {"code": "...", "message": "...", "fields": {}}}`: 400 for invalid input, 502 for provider failure, 504 for an exhausted request budget.

</details>

## Project structure

```text
.
├── backend/        Django API, settings, integration tests
├── route_weather/  Routing, weather, risk, ranking engine
├── frontend/       React app and browser tests
└── docs/           Application preview
```

## Configuration

| Variable | Purpose |
|---|---|
| `MAPBOX_ACCESS_TOKEN` | Required backend routing/geocoding token |
| `SECRET_KEY` | Random local Django secret; stable secret when hosted |
| `OPEN_METEO_API_KEY` | Optional; public endpoint needs no key |
| `ALLOWED_HOSTS` | Comma-separated backend hostnames |
| `CORS_ALLOWED_ORIGINS` | Frontend origins when calling across origins; unnecessary with the Vite proxy |
| `VITE_API_BASE_URL` | Default empty; local proxy forwards `/api/*` and `/health/*` |
| `VITE_MAP_STYLE_URL` | Optional basemap override; default CARTO Positron |

All defaults: [backend `.env.example`](.env.example) · [frontend `.env.example`](frontend/.env.example).

Provider credentials belong on the backend. `VITE_` values are public in the browser.

## Deployment

**Frontend: Vercel** (`frontend/`) · **Backend: Railway** (repository root, Dockerfile). Set Vercel’s `VITE_API_BASE_URL` to the Railway origin and Railway’s `CORS_ALLOWED_ORIGINS` to the exact Vercel origin.

## Tests

<details>
<summary><strong>Backend commands and coverage</strong></summary>

From the repository root:

```sh
uv run --all-packages pytest
uv run --all-packages python backend/manage.py check
RUN_SERVER_TESTS=1 uv run --all-packages pytest backend/tests/test_server_concurrency.py
```

Covers geometry, ETAs, risk boundaries, load overrides, missing weather, ranking, and provider failures. Opt-in concurrency tests use local mock providers and Gunicorn; no external quota required.

</details>

<details>
<summary><strong>Frontend commands and coverage</strong></summary>

From `frontend/`:

```sh
npm run typecheck
npm run lint
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Covers validation, departure selection, warm-up, stale responses, corridor retries/caching, and frame rendering. Mocked browser tests check map route selection and slider movement without another request.

Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to use an installed Chromium instead of downloading one.

</details>

## Limits

- **Not truck-specific navigation:** no height, weight, hazmat, or road-restriction validation. ETAs exclude rest stops and segment-specific traffic.
- **Forecast availability varies:** coverage, rate limits, and provider outages apply. The slider starts at the current UTC forecast hour, independently of departure.
- **Bounded results:** fewer than 3 distinct routes are possible. Corridor output over 300 points is rejected rather than silently resampled.
- **Planning aid:** check current conditions, closures, and official advisories before driving.

Weather data by [Open-Meteo.com](https://open-meteo.com/). Map attribution appears in the app.
