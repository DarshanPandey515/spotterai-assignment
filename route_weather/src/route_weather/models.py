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
    risk: Optional[RiskLevel]


@dataclass
class RouteAssessment:
    route: Route
    checkpoints: list[Checkpoint]
    severe_miles: float
    high_miles: float
    avg_risk: Optional[float]
    total_duration_hours: float
    is_recommended: bool = False
    covered_miles: float = 0.0
    uncovered_miles: float = 0.0

    @property
    def is_eligible(self) -> bool:
        return bool(self.checkpoints) and all(
            checkpoint.risk not in (None, RiskLevel.NO_TRAVEL)
            for checkpoint in self.checkpoints
        )


@dataclass(frozen=True)
class ResultWarning:
    code: str
    message: str


@dataclass
class RoutingResult:
    routes: list[Route]
    warnings: list[ResultWarning]


@dataclass
class ForecastResult:
    forecasts: dict[GeoPoint, list[HourlyWeather]]
    warnings: list[ResultWarning]


@dataclass
class TripResult:
    routes: list[RouteAssessment]
    warnings: list[ResultWarning]


@dataclass
class CorridorFrame:
    hour: int
    timestamp: datetime
    risks: list[RiskLevel | None]


@dataclass
class CorridorResult:
    forecast_start_at: datetime
    forecast_end_at: datetime
    grid_spacing_km: float
    points: list[GeoPoint]
    frames: list[CorridorFrame]
    warnings: list[ResultWarning]
