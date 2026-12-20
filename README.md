# spotterai-assignment

Route weather-risk comparison CLI.

Known limits:

- Routing uses Mapbox Directions, which returns up to 3 routes; some origin/destination pairs yield only 2.
- Weather uses the OpenWeatherMap 5-day / 3-hour forecast, so ETAs more than ~5 days out have no forecast and are marked `No Travel`.
- Departures in the past are rejected; pass a future `--depart` time.
