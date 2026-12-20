from spotterai_assignment.core.models import Checkpoint, RiskLevel, Route, RouteAssessment


def _segment_lengths(checkpoints: list[Checkpoint], total_distance_m: float) -> list[float]:
    lengths = []
    previous = 0.0
    
    for checkpoint in checkpoints:
        lengths.append(checkpoint.distance_m - previous)
        previous = checkpoint.distance_m
    
    if checkpoints:
        lengths[-1] = total_distance_m - (
            checkpoints[-2].distance_m if len(checkpoints) > 1 else 0.0
        )
    
    return lengths


def assess_route(route: Route, checkpoints: list[Checkpoint]) -> RouteAssessment:
    lengths = _segment_lengths(checkpoints, route.distance_m)
    
    severe_miles = 0.0
    high_miles = 0.0
    weighted_risk = 0.0
    total_length = 0.0
    uncovered_miles = 0.0

    for checkpoint, length in zip(checkpoints, lengths):
        miles = length / 1609.344
        if checkpoint.risk is None:
            uncovered_miles += miles
            continue
        total_length += miles
    
        if checkpoint.risk in (RiskLevel.SEVERE, RiskLevel.NO_TRAVEL):
            severe_miles += miles
    
        if checkpoint.risk is RiskLevel.HIGH:
            high_miles += miles
    
        weighted_risk += checkpoint.risk.score * miles

    avg_risk = weighted_risk / total_length if total_length else None
    
    return RouteAssessment(
        route=route,
        checkpoints=checkpoints,
        severe_miles=severe_miles,
        high_miles=high_miles,
        avg_risk=avg_risk,
        total_duration_hours=route.duration_s / 3600,
        covered_miles=total_length,
        uncovered_miles=uncovered_miles,
    )


def recommend(assessments: list[RouteAssessment]) -> list[RouteAssessment]:
    for assessment in assessments:
        assessment.is_recommended = False

    ordered = sorted(
        assessments,
        key=lambda item: (
            not item.is_eligible,
            item.severe_miles,
            item.high_miles,
            item.avg_risk if item.avg_risk is not None else float("inf"),
            item.total_duration_hours,
        ),
    )
    
    if ordered and ordered[0].is_eligible:
        ordered[0].is_recommended = True
    
    return ordered