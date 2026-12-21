import unittest
from unittest.mock import patch

import httpx

from route_weather.models import GeoPoint, Route
from route_weather.providers import routing


def route(offset=0, distance=100000):
    return Route(
        [GeoPoint(0, 0), GeoPoint(offset, 0.5), GeoPoint(0, 1)], distance, 3600
    )


from route_weather.errors import ProviderFailure


class RoutingTests(unittest.TestCase):
    def test_geometry_duplicates_and_distinct_paths(self):
        self.assertFalse(routing._distinct(route(), [route()]))
        self.assertTrue(routing._distinct(route(0.1), [route()]))

    @patch.object(routing, "_request_routes")
    def test_primary_failure_propagates(self, request):
        request.side_effect = httpx.ConnectError("offline")
        with self.assertRaises(ProviderFailure):
            routing.get_routes(GeoPoint(0, 0), GeoPoint(0, 1))

    @patch.object(routing, "_request_routes")
    def test_probe_auth_and_rate_limit_preserve_routes(self, request):
        for status in (401, 429):
            response = httpx.Response(
                status, request=httpx.Request("GET", "https://example.test")
            )
            request.side_effect = [
                [route()],
                httpx.HTTPStatusError(
                    "failed", request=response.request, response=response
                ),
            ]
            result = routing.get_routes(GeoPoint(0, 0), GeoPoint(0, 1))
            self.assertEqual(result.warnings[0].code, "route_probe_failed")
            self.assertEqual(len(result.routes), 1)

    @patch.object(routing, "_request_routes")
    def test_budget_and_detour_rejection(self, request):
        request.side_effect = [[route()]] + [
            [route(0.2, 200000)]
        ] * routing.config.ROUTE_PROBE_BUDGET
        result = routing.get_routes(GeoPoint(0, 0), GeoPoint(0, 1))
        self.assertEqual(len(result.routes), 1)
        self.assertEqual(request.call_count, 1 + routing.config.ROUTE_PROBE_BUDGET)

    @patch.object(routing, "_request_routes")
    def test_stops_at_three(self, request):
        request.return_value = [route(), route(0.1), route(-0.1)]
        self.assertEqual(
            len(routing.get_routes(GeoPoint(0, 0), GeoPoint(0, 1)).routes), 3
        )
        self.assertEqual(request.call_count, 1)

    def test_invalid_coordinates(self):
        with self.assertRaises(ValueError):
            routing.get_routes(GeoPoint(91, 0), GeoPoint(0, 1))
