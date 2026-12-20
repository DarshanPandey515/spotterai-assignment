from spotterai_assignment.core.models import RiskLevel


def classify_wind(mph: float) -> RiskLevel:
    if mph >= 55:
        return RiskLevel.NO_TRAVEL
    
    if mph >= 45:
        return RiskLevel.SEVERE
    
    if mph >= 35:
        return RiskLevel.HIGH
    
    if mph >= 25:
        return RiskLevel.MODERATE
    
    return RiskLevel.LOW


def classify_rain(in_hr: float) -> RiskLevel:
    if in_hr > 1.00:
        return RiskLevel.NO_TRAVEL
    
    if in_hr >= 0.50:
        return RiskLevel.SEVERE
    
    if in_hr >= 0.25:
        return RiskLevel.HIGH
    
    if in_hr >= 0.10:
        return RiskLevel.MODERATE
    
    return RiskLevel.LOW


def classify_snow(in_hr: float) -> RiskLevel:
    if in_hr > 3.0:
        return RiskLevel.NO_TRAVEL
    
    if in_hr >= 2.0:
        return RiskLevel.SEVERE
    
    if in_hr >= 1.0:
        return RiskLevel.HIGH
    
    if in_hr >= 0.5:
        return RiskLevel.MODERATE
    
    return RiskLevel.LOW


def apply_load_rules(risk: RiskLevel, wind_mph: float, load_lb: float) -> RiskLevel:
    if wind_mph >= 55:
        return RiskLevel.NO_TRAVEL
    
    if wind_mph >= 45 and load_lb > 30000:
        return RiskLevel.NO_TRAVEL
    
    if wind_mph >= 35 and load_lb > 40000:
        return max(risk, RiskLevel.SEVERE, key=lambda level: level.score)
    
    return risk


def assess_checkpoint(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_lb: float,
) -> RiskLevel:
    risk = max(
        classify_wind(wind_mph),
        classify_rain(rain_in_hr),
        classify_snow(snow_in_hr),
        key=lambda level: level.score,
    )
    
    return apply_load_rules(risk, wind_mph, load_lb)