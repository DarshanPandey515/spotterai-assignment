import unittest
from datetime import datetime, timezone

from spotterai_assignment.core.models import (
    Checkpoint,
    GeoPoint,
    RiskLevel,
    Route,
    RouteAssessment,
)
from spotterai_assignment.services.recommendation import assess_route, recommend


def _route(distance_m: float, duration_s: float) -> Route:
    return Route(geometry=[GeoPoint(0.0, 0.0)], distance_m=distance_m, duration_s=duration_s)


def _checkpoint(distance_m: float, risk: RiskLevel) -> Checkpoint:
    return Checkpoint(
        point=GeoPoint(0.0, 0.0),
        distance_m=distance_m,
        eta=datetime(2026, 1, 1, tzinfo=timezone.utc),
        wind_mph=0.0,
        rain_in_hr=0.0,
        snow_in_hr=0.0,
        risk=risk,
        segment_m=0.0,
    )


class AssessRouteTests(unittest.TestCase):
    def test_segment_miles_and_weighted_risk(self):
        route = _route(distance_m=1609.344, duration_s=3600)
        checkpoints = [
            _checkpoint(804.672, RiskLevel.HIGH),
            _checkpoint(1609.344, RiskLevel.LOW),
        ]

        assessment = assess_route(route, checkpoints)

        self.assertAlmostEqual(assessment.severe_miles, 0.0)
        self.assertAlmostEqual(assessment.high_miles, 0.5)
        self.assertAlmostEqual(assessment.avg_risk, 2.0)
        self.assertAlmostEqual(assessment.total_duration_hours, 1.0)


class RecommendOrderTests(unittest.TestCase):
    def test_shortest_duration_wins_when_risk_ties(self):
        slow = RouteAssessment(_route(2000, 7200), [], 0.0, 0.0, 1.0, 2.0)
        fast = RouteAssessment(_route(1000, 3600), [], 0.0, 0.0, 1.0, 1.0)

        ordered = recommend([slow, fast])

        self.assertIs(ordered[0], fast)
        self.assertTrue(fast.is_recommended)
        self.assertFalse(slow.is_recommended)

    def test_severe_miles_outrank_duration(self):
        fast_but_severe = RouteAssessment(_route(1000, 1800), [], 10.0, 0.0, 2.0, 0.5)
        slow_but_clear = RouteAssessment(_route(2000, 7200), [], 0.0, 0.0, 1.0, 2.0)

        ordered = recommend([fast_but_severe, slow_but_clear])

        self.assertIs(ordered[0], slow_but_clear)


if __name__ == "__main__":
    unittest.main()
