from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class RiskLevel(Enum):
    LOW = "Low"
    MODERATE = "Moderate"
    HIGH = "High"
    SEVERE = "Severe"
    NO_TRAVEL = "No Travel"

    @property
    def score(self) -> int:
        return {
            RiskLevel.LOW: 1,
            RiskLevel.MODERATE: 2,
            RiskLevel.HIGH: 3,
            RiskLevel.SEVERE: 4,
            RiskLevel.NO_TRAVEL: 5,
        }[self]


@dataclass(frozen=True)
class GeoPoint:
    lat: float
    lon: float


@dataclass
class Route:
    geometry: list[GeoPoint]
    distance_m: float
    duration_s: float


@dataclass
class HourlyWeather:
    dt: datetime
    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


@dataclass
class Checkpoint:
    point: GeoPoint
    distance_m: float
    eta: datetime
    wind_mph: Optional[float]
    rain_in_hr: Optional[float]
    snow_in_hr: Optional[float]
    risk: RiskLevel
    segment_m: float


@dataclass
class RouteAssessment:
    route: Route
    checkpoints: list[Checkpoint]
    severe_miles: float
    high_miles: float
    avg_risk: float
    total_duration_hours: float
    is_recommended: bool = False