import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from typer.testing import CliRunner

from spotterai_assignment.cli import app
from spotterai_assignment.core import pipeline
from spotterai_assignment.core.geometry import checkpoints_at_intervals
from spotterai_assignment.core.models import GeoPoint, Route


class PipelineTests(unittest.TestCase):
    def test_invalid_intervals_fail_before_services(self):
        for interval in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                pipeline.run(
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

    @patch.object(pipeline.weather, "get_forecasts")
    @patch.object(pipeline.routing, "get_routes")
    @patch.object(pipeline.geocoding, "geocode")
    def test_cli_unknown_weather_remains_readable(self, geocode, routes, forecasts):
        geocode.return_value = GeoPoint(0, 0)
        routes.return_value = [Route([GeoPoint(0, 0), GeoPoint(0, 1)], 100000, 3600)]
        forecasts.side_effect = lambda points, last: {point: [] for point in points}
        result = CliRunner().invoke(
            app,
            [
                "route",
                "--origin",
                "a",
                "--destination",
                "b",
                "--depart",
                (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
                "--weight",
                "1000",
                "--verbose",
            ],
        )
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("No fully-covered route", result.output)
        self.assertIn("Weather unavailable", result.output)
        self.assertEqual(forecasts.call_count, 1)
