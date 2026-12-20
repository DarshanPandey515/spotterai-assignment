# Weather-aware truck routing

Python 3.13+ CLI for comparing driving routes using weather at estimated checkpoint arrival times and load-dependent risk rules. React/Django and the map UI are the next phase.

## Setup

Install [uv](https://docs.astral.sh/uv/), then run:

```sh
uv sync
```

Create a local `.env` containing `MAPBOX_ACCESS_TOKEN=your_token`. Do not commit this file. Mapbox is required for geocoding and directions. Public Open-Meteo access requires no key.

```sh
uv run spotterai-assignment route \
  --origin "Chicago, IL" \
  --destination "Denver, CO" \
  --depart "$(uv run python -c 'from datetime import datetime, timedelta, timezone; print((datetime.now(timezone.utc) + timedelta(hours=1)).isoformat())')" \
  --weight 35000 \
  --interval 50 \
  --verbose
```

Departure accepts ISO 8601 with a timezone offset; a missing offset means UTC. Output ETAs are UTC. Weight is pounds and interval is miles. Use 10, 25, or 50 miles for the assessment; other finite positive intervals also work. Past departures are rejected by design. Historical replay is deferred.

## Calculation and coverage

The pipeline geocodes endpoints, discovers routes, prepares distance-based checkpoints, batches unique locations for weather, calculates checkpoint risk, and ranks eligible routes.

Checkpoint distances use the provider's route length; ETAs scale linearly with distance and end at the provider's arrival time. They do not include driver rest stops or segment-specific traffic. A checkpoint represents the segment ending at that checkpoint. The origin represents zero miles but must still have weather for recommendation eligibility.

Risk is the worst of wind, rain, and snow, followed by load rules that can only increase risk. Rankings prioritize Severe/No Travel miles, High miles, distance-weighted average risk, then duration. A recommendation is a relative comparison, not a guarantee of safe travel; a fully covered route can still contain No Travel conditions.

Unavailable weather has no risk score. It contributes to uncovered miles, never severe miles or a zero-risk average. Average risk uses covered miles only and is unavailable when no miles are covered. Only nonempty routes with weather at every checkpoint are eligible for an automatic recommendation. Incomplete routes remain visible.

## Weather

[Open-Meteo](https://open-meteo.com/en/docs) supplies hourly output for the days needed through arrival, up to 16 forecast days counted from the current UTC date. Actual returned slots determine coverage; requesting a horizon does not guarantee every field is available. Hourly output can be derived from coarser model output, and distant forecasts are less certain.

Rain and showers are added. Snowfall is snow depth, not liquid-equivalent precipitation. Response `hourly_units` controls conversion to mph and inches/hour. The live imperial response returned `mp/h` for wind and `inch` for rain, showers, and snowfall; centimetre snowfall is also supported and tested.

Precipitation at timestamp T represents the preceding hour. ETA 14:30 uses the slot ending 15:00; exactly 15:00 uses 15:00. The slot's wind value is used as the hourly wind estimate. Missing slots are never filled by a nearest-neighbor tolerance. The first returned precipitation interval can cover an ETA before its ending timestamp; no weather is extended beyond a returned interval.

Requests are batched and cached in memory with expiry and LRU eviction. Invalid or failed batches become unavailable and are not cached as successful forecasts. There are no automatic retries. Multi-location batching reduces HTTP overhead; provider quota accounting can still depend on locations, variables, and forecast length.

Open-Meteo data attribution: [Open-Meteo](https://open-meteo.com/) and its weather data providers, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The public service is for noncommercial use; review [terms](https://open-meteo.com/en/terms) before deployment. Paid access uses an optional key and the customer host.

## Route discovery

Mapbox alternatives are deduplicated first. If fewer than three remain, at most four additional requests probe offsets on either side of the primary route's midpoint. Offsets scale with route distance and are capped. Mapbox snaps submitted coordinates to its road network.

Candidates exceeding the detour allowance, showing sampled backtracking, or overlapping accepted routes too much are rejected. Similarity measures distance-weighted sampled proximity to route segments in both directions. These are bounded heuristics, not an exhaustive search or proof that another route does not exist. Narrow or short corridors may return fewer than three routes.

A failed primary request fails the operation. Probe failures, including 401 and 429, stop additional discovery and preserve accepted routes. The CLI reports a route shortfall honestly. Mapbox's driving profile is used; vehicle dimensions and legal truck restrictions are not modeled.

## Configuration

All numeric settings below must be finite and positive; integer settings must be integral. Overlap is at most 1 and sample count is at least 3.

| Environment variable | Default | Meaning |
|---|---|---|
| `MAPBOX_ACCESS_TOKEN` | Required | Mapbox credential |
| `MAPBOX_BASE_URL` | `https://api.mapbox.com` | Directions/geocoding host |
| `OPEN_METEO_API_KEY` | Empty | Optional paid-service credential |
| `OPEN_METEO_BASE_URL` | Public host, or customer host with key | Weather host |
| `WEATHER_BATCH_SIZE` | 40 | Locations per HTTP request |
| `WEATHER_CACHE_TTL` | 1800 | Seconds before cached forecasts expire |
| `WEATHER_CACHE_SIZE` | 500 | Maximum location/request entries |
| `ROUTE_PROBE_BUDGET` | 4 | Maximum additional routing requests |
| `ROUTE_MAX_DETOUR` | 0.20 | Maximum fractional extra distance for probes |
| `ROUTE_OVERLAP_THRESHOLD` | 0.80 | Duplicate overlap threshold |
| `ROUTE_PROXIMITY_M` | 1000 | Maximum similarity corridor radius, metres |
| `ROUTE_SAMPLE_COUNT` | 100 | Approximate equal-distance geometry samples |
| `ROUTE_OFFSET_RATIO` | 0.02 | Base waypoint offset as fraction of route length |
| `ROUTE_MAX_OFFSET_M` | 50000 | Maximum waypoint offset, metres |

Similarity tolerance is reduced for short routes using the configured offset ratio. No OWM or ORS credentials are used.

## Validation

```sh
uv run python -m unittest discover -s tests -v
uvx ruff check --isolated --select E4,E7,E9,F src tests
uvx ruff format --check src tests
```

Tests mock providers and clocks; they do not consume API quotas. Run the example route command for a manual live smoke test. The implementation smoke test returned three Chicago–Denver routes with complete weather coverage and one recommendation.

Live weather checklist: request imperial units, inspect `hourly_units` including the exact snowfall and wind strings, verify the parser's conversion, and exercise a multi-location response. Never log credentials or credential-bearing request URLs. If routing fails, check the token and provider availability. If coverage is missing, check the forecast horizon, provider response, and network access before treating it as a weather hazard.

Remaining assessment work is tracked in `.docs.md`: Django API, React UI, map/checkpoints, corridor heatmap, 0–48-hour slider, hosting, and walkthrough.
