import unittest
from datetime import datetime, timezone

from route_weather.models import (
    Checkpoint,
    GeoPoint,
    RiskLevel,
    Route,
    RouteAssessment,
)
from route_weather.recommendation import assess_route, recommend


def _route(distance_m: float, duration_s: float) -> Route:
    return Route(
        geometry=[GeoPoint(0.0, 0.0)], distance_m=distance_m, duration_s=duration_s
    )


def _checkpoint(distance_m: float, risk: RiskLevel) -> Checkpoint:
    return Checkpoint(
        point=GeoPoint(0.0, 0.0),
        distance_m=distance_m,
        eta=datetime(2026, 1, 1, tzinfo=timezone.utc),
        wind_mph=0.0,
        rain_in_hr=0.0,
        snow_in_hr=0.0,
        risk=risk,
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
    def test_unknown_origin_prevents_recommendation(self):
        route = _route(1000, 3600)
        assessment = assess_route(
            route, [_checkpoint(0, None), _checkpoint(1000, RiskLevel.LOW)]
        )
        self.assertEqual(assessment.uncovered_miles, 0)
        self.assertFalse(recommend([assessment])[0].is_recommended)

    def test_no_travel_origin_prevents_recommendation(self):
        assessment = assess_route(
            _route(1000, 3600),
            [_checkpoint(0, RiskLevel.NO_TRAVEL), _checkpoint(1000, RiskLevel.LOW)],
        )
        self.assertEqual(assessment.severe_miles, 0)
        self.assertEqual(assessment.uncovered_miles, 0)
        self.assertFalse(assessment.is_eligible)
        self.assertFalse(recommend([assessment])[0].is_recommended)

    def test_severe_route_remains_eligible_ahead_of_no_travel(self):
        blocked = assess_route(
            _route(1000, 1800),
            [_checkpoint(0, RiskLevel.NO_TRAVEL), _checkpoint(1000, RiskLevel.LOW)],
        )
        severe = assess_route(
            _route(1000, 3600), [_checkpoint(1000, RiskLevel.SEVERE)]
        )
        ordered = recommend([blocked, severe])
        self.assertIs(ordered[0], severe)
        self.assertTrue(severe.is_eligible)
        self.assertTrue(severe.is_recommended)
        self.assertFalse(blocked.is_recommended)

    def test_no_travel_and_missing_weather_have_no_recommendation(self):
        blocked = assess_route(
            _route(1000, 3600), [_checkpoint(1000, RiskLevel.NO_TRAVEL)]
        )
        missing = assess_route(_route(1000, 3600), [_checkpoint(1000, None)])
        ordered = recommend([blocked, missing])
        self.assertTrue(all(not item.is_eligible for item in ordered))
        self.assertTrue(all(not item.is_recommended for item in ordered))
        self.assertAlmostEqual(blocked.severe_miles, 1000 / 1609.344)

    def test_all_no_travel_routes_have_no_recommendation(self):
        assessments = [
            assess_route(
                _route(1000, seconds), [_checkpoint(1000, RiskLevel.NO_TRAVEL)]
            )
            for seconds in (1800, 3600)
        ]
        assessments[0].is_recommended = True
        self.assertTrue(
            all(not item.is_recommended for item in recommend(assessments))
        )

    def test_all_unknown_has_no_average(self):
        assessment = assess_route(_route(1000, 3600), [_checkpoint(1000, None)])
        self.assertIsNone(assessment.avg_risk)
        self.assertGreater(assessment.uncovered_miles, 0)

    def test_flags_reset(self):
        assessment = assess_route(
            _route(1000, 3600), [_checkpoint(1000, RiskLevel.LOW)]
        )
        recommend([assessment])
        assessment.checkpoints[0].risk = None
        recommend([assessment])
        self.assertFalse(assessment.is_recommended)

    def test_shortest_duration_wins_when_risk_ties(self):
        slow = RouteAssessment(
            _route(2000, 7200), [_checkpoint(1000, RiskLevel.LOW)], 0.0, 0.0, 1.0, 2.0
        )
        fast = RouteAssessment(
            _route(1000, 3600), [_checkpoint(1000, RiskLevel.LOW)], 0.0, 0.0, 1.0, 1.0
        )

        ordered = recommend([slow, fast])

        self.assertIs(ordered[0], fast)
        self.assertTrue(fast.is_recommended)
        self.assertFalse(slow.is_recommended)

    def test_severe_miles_outrank_duration(self):
        fast_but_severe = RouteAssessment(
            _route(1000, 1800),
            [_checkpoint(1000, RiskLevel.SEVERE)],
            10.0,
            0.0,
            2.0,
            0.5,
        )
        slow_but_clear = RouteAssessment(
            _route(2000, 7200), [_checkpoint(1000, RiskLevel.LOW)], 0.0, 0.0, 1.0, 2.0
        )

        ordered = recommend([fast_but_severe, slow_but_clear])

        self.assertIs(ordered[0], slow_but_clear)


if __name__ == "__main__":
    unittest.main()
