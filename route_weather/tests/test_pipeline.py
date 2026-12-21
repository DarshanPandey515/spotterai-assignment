import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch


from route_weather import pipeline
from route_weather.geometry import checkpoints_at_intervals
from route_weather.models import GeoPoint, Route, RoutingResult, ForecastResult


class PipelineTests(unittest.TestCase):
    def test_invalid_intervals_fail_before_services(self):
        for interval in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                pipeline.assess_trip(
                    "a",
                    "b",
                    datetime.now(timezone.utc) + timedelta(hours=1),
                    0,
                    interval,
                )
            with self.assertRaises(ValueError):
                checkpoints_at_intervals([GeoPoint(0, 0)], [0], interval)

    def test_final_checkpoint_matches_provider(self):
        departure = datetime.now(timezone.utc)
        route = Route([GeoPoint(0, 0), GeoPoint(0, 1)], 120000, 7200)
        checkpoints = pipeline._prepare_checkpoints(route, departure, 25)
        self.assertAlmostEqual(checkpoints[-1].distance_m, route.distance_m)
        self.assertEqual(
            checkpoints[-1].eta, departure + timedelta(seconds=route.duration_s)
        )


class InputValidationTests(unittest.TestCase):
    def test_past_departure_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.assess_trip(
                "a", "b", datetime.now(timezone.utc) - timedelta(hours=1), 1000
            )

    def test_negative_or_nonfinite_load_rejected(self):
        for load in (-1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                pipeline.assess_trip(
                    "a", "b", datetime.now(timezone.utc) + timedelta(hours=1), load
                )

    @patch.object(pipeline.weather, "get_forecasts")
    @patch.object(pipeline.routing, "get_routes")
    @patch.object(pipeline.geocoding, "geocode")
    def test_complete_pipeline_ranks_and_counts_distance(
        self, geocode, routes, forecasts
    ):
        from route_weather.models import HourlyWeather

        geocode.return_value = GeoPoint(0, 0)
        routes.return_value = RoutingResult(
            [Route([GeoPoint(0, 0), GeoPoint(0, 1)], 100000, 3600)], []
        )
        departure = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(
            minute=0, second=0, microsecond=0
        )
        forecasts.side_effect = lambda points, last: ForecastResult(
            {
                point: [HourlyWeather(departure, 0, 0, 0), HourlyWeather(last, 0, 0, 0)]
                for point in points
            },
            [],
        )
        assessment = pipeline.assess_trip("a", "b", departure, 1000).routes[0]
        self.assertTrue(assessment.is_recommended)
        self.assertAlmostEqual(
            assessment.covered_miles + assessment.uncovered_miles, 100000 / 1609.344
        )
