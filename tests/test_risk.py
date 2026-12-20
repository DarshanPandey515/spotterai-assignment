import unittest

from spotterai_assignment.core.models import RiskLevel
from spotterai_assignment.services.risk import (
    apply_load_rules,
    assess_checkpoint,
    classify_rain,
    classify_snow,
    classify_wind,
)


class RiskBoundaryTests(unittest.TestCase):
    def test_wind_boundaries(self):
        cases = [
            (24.9, RiskLevel.LOW),
            (25.0, RiskLevel.MODERATE),
            (35.0, RiskLevel.HIGH),
            (45.0, RiskLevel.SEVERE),
            (55.0, RiskLevel.NO_TRAVEL),
        ]
        for mph, expected in cases:
            with self.subTest(mph=mph):
                self.assertIs(classify_wind(mph), expected)

    def test_rain_and_snow_boundaries(self):
        self.assertIs(classify_rain(0.09), RiskLevel.LOW)
        self.assertIs(classify_rain(0.10), RiskLevel.MODERATE)
        self.assertIs(classify_rain(0.50), RiskLevel.SEVERE)
        self.assertIs(classify_rain(1.01), RiskLevel.NO_TRAVEL)
        self.assertIs(classify_snow(0.49), RiskLevel.LOW)
        self.assertIs(classify_snow(1.0), RiskLevel.HIGH)
        self.assertIs(classify_snow(3.01), RiskLevel.NO_TRAVEL)

    def test_worst_factor_wins(self):
        self.assertIs(assess_checkpoint(5.0, 0.6, 0.0, 0.0), RiskLevel.SEVERE)


class LoadOverrideTests(unittest.TestCase):
    def test_high_wind_ignores_load(self):
        self.assertIs(apply_load_rules(RiskLevel.LOW, 55.0, 0.0), RiskLevel.NO_TRAVEL)

    def test_heavy_load_with_severe_wind_is_no_travel(self):
        self.assertIs(
            apply_load_rules(RiskLevel.HIGH, 45.0, 31000), RiskLevel.NO_TRAVEL
        )

    def test_heavy_load_upgrades_high_wind_to_severe(self):
        self.assertIs(apply_load_rules(RiskLevel.HIGH, 35.0, 41000), RiskLevel.SEVERE)

    def test_load_never_downgrades_no_travel(self):
        self.assertIs(assess_checkpoint(40, 1.5, 0, 45000), RiskLevel.NO_TRAVEL)
        self.assertIs(assess_checkpoint(40, 0, 4, 45000), RiskLevel.NO_TRAVEL)

    def test_light_load_keeps_base_risk(self):
        self.assertIs(
            apply_load_rules(RiskLevel.MODERATE, 30.0, 10000), RiskLevel.MODERATE
        )


if __name__ == "__main__":
    unittest.main()
