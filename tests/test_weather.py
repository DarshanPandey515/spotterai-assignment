import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import httpx

from spotterai_assignment.core.models import GeoPoint
from spotterai_assignment.services import weather


def payload(snow_unit="inch"):
    return {
        "hourly_units": {
            "time": "unixtime",
            "wind_speed_10m": "mp/h",
            "rain": "inch",
            "showers": "inch",
            "snowfall": snow_unit,
        },
        "hourly": {
            "time": [1893492000],
            "wind_speed_10m": [30],
            "rain": [0.1],
            "showers": [0.2],
            "snowfall": [2.54],
        },
    }


class WeatherTests(unittest.TestCase):
    def setUp(self):
        weather._cache.clear()

    def test_live_observed_imperial_units(self):
        item = weather._parse_forecast(payload())[0]
        self.assertAlmostEqual(item.rain_in_hr, 0.3)
        self.assertEqual(item.snow_in_hr, 2.54)
        self.assertEqual(item.wind_mph, 30)

    def test_centimeter_snow_conversion(self):
        self.assertAlmostEqual(weather._parse_forecast(payload("cm"))[0].snow_in_hr, 1)

    def test_null_is_unavailable(self):
        data = payload()
        data["hourly"]["showers"] = [None]
        self.assertEqual(weather._parse_forecast(data), [])

    def test_unknown_unit_rejected(self):
        with self.assertRaises(ValueError):
            weather._parse_forecast(payload("feet"))

    def test_exact_ceiling_slot_and_missing_intervals(self):
        forecast = weather._parse_forecast(payload())
        instant = forecast[0].dt
        self.assertIs(weather.weather_at(forecast, instant), forecast[0])
        self.assertIs(
            weather.weather_at(forecast, instant - timedelta(minutes=30)), forecast[0]
        )
        self.assertIsNone(weather.weather_at(forecast, instant - timedelta(hours=1)))
        self.assertIsNone(weather.weather_at(forecast, instant + timedelta(seconds=1)))

    @patch("spotterai_assignment.services.weather.httpx.Client")
    def test_batches_cache_and_expiry(self, client_type):
        client = client_type.return_value.__enter__.return_value
        response = MagicMock()
        response.json.return_value = payload()
        client.get.return_value = response
        points = [GeoPoint(1, 2), GeoPoint(3, 4), GeoPoint(1, 2)]
        with patch.object(weather.config, "WEATHER_BATCH_SIZE", 1):
            with patch.object(weather.time, "monotonic", return_value=0):
                result = weather.get_forecasts(points, datetime.now(timezone.utc))
                self.assertEqual(len(result), 2)
                self.assertEqual(client.get.call_count, 2)
                weather.get_forecasts(points, datetime.now(timezone.utc))
                self.assertEqual(client.get.call_count, 2)
            with patch.object(weather.time, "monotonic", return_value=10000):
                weather.get_forecasts(points, datetime.now(timezone.utc))
                self.assertEqual(client.get.call_count, 4)

    @patch("spotterai_assignment.services.weather.httpx.Client")
    def test_failure_not_cached(self, client_type):
        client = client_type.return_value.__enter__.return_value
        client.get.side_effect = httpx.ConnectError("offline")
        point = GeoPoint(1, 2)
        self.assertEqual(
            weather.get_forecasts([point], datetime.now(timezone.utc))[point], []
        )
        self.assertFalse(weather._cache)

    @patch("spotterai_assignment.services.weather.httpx.Client")
    def test_partial_batch_rejected(self, client_type):
        client = client_type.return_value.__enter__.return_value
        client.get.return_value.json.return_value = [payload()]
        points = [GeoPoint(1, 2), GeoPoint(3, 4)]
        self.assertTrue(
            all(
                not items
                for items in weather.get_forecasts(
                    points, datetime.now(timezone.utc)
                ).values()
            )
        )
        self.assertFalse(weather._cache)


class ForecastWindowTests(unittest.TestCase):
    def setUp(self):
        weather._cache.clear()

    @patch("spotterai_assignment.services.weather.httpx.Client")
    def test_midnight_ceiling_requests_next_day(self, client_type):
        client = client_type.return_value.__enter__.return_value
        client.get.return_value.json.return_value = payload()
        now = datetime(2030, 1, 1, 12, tzinfo=timezone.utc)
        with patch.object(weather, "datetime") as clock:
            clock.now.return_value = now
            clock.fromtimestamp.side_effect = datetime.fromtimestamp
            weather.get_forecasts([GeoPoint(1, 2)], now.replace(hour=23, minute=30))
        self.assertEqual(client.get.call_args.kwargs["params"]["forecast_days"], 2)

    @patch("spotterai_assignment.services.weather.httpx.Client")
    def test_horizon_cap_and_lru_capacity(self, client_type):
        client = client_type.return_value.__enter__.return_value
        client.get.return_value.json.return_value = [payload(), payload()]
        with patch.object(weather.config, "WEATHER_CACHE_SIZE", 1):
            result = weather.get_forecasts(
                [GeoPoint(1, 2), GeoPoint(3, 4)],
                datetime.now(timezone.utc) + timedelta(days=30),
            )
        self.assertEqual(len(result), 2)
        self.assertEqual(len(weather._cache), 1)
        self.assertEqual(client.get.call_args.kwargs["params"]["forecast_days"], 16)

    def test_missing_middle_hour_is_not_bridged(self):
        item = weather._parse_forecast(payload())[0]
        later = weather.HourlyWeather(item.dt + timedelta(hours=2), 0, 0, 0)
        self.assertIsNone(
            weather.weather_at([item, later], item.dt + timedelta(minutes=30))
        )

    def test_malformed_columns_rejected(self):
        data = payload()
        data["hourly"]["rain"] = []
        with self.assertRaises(ValueError):
            weather._parse_forecast(data)
