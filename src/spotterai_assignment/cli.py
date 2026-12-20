from datetime import datetime

import httpx
import typer

from spotterai_assignment.core import pipeline

app = typer.Typer()


@app.callback()
def main():
    pass


@app.command()
def route(
    origin: str = typer.Option(..., "--origin", "-o"),
    destination: str = typer.Option(..., "--destination", "-d"),
    depart: str = typer.Option(..., "--depart"),
    weight: float = typer.Option(..., "--weight", "-w"),
    interval: float = typer.Option(25.0, "--interval", "-i"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
):
    try:
        departure = datetime.fromisoformat(depart)
        assessments = pipeline.run(origin, destination, departure, weight, interval)
    except httpx.HTTPError:
        typer.secho("Routing or weather service request failed", fg=typer.colors.RED)
        raise typer.Exit(code=1)
    except ValueError as error:
        typer.secho(f"Error: {error}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    typer.echo("Route Comparison")
    typer.echo(
        "Route  Distance(mi)  Duration(h)  Severe(mi)  High(mi)  AvgRisk  Uncovered(mi)  Recommended"
    )

    for index, assessment in enumerate(assessments, start=1):
        average = (
            f"{assessment.avg_risk:.2f}"
            if assessment.avg_risk is not None
            else "unavailable"
        )
        typer.echo(
            f"{index:<6} {assessment.route.distance_m / 1609.344:<12.1f} "
            f"{assessment.total_duration_hours:<11.2f} "
            f"{assessment.severe_miles:<11.1f} "
            f"{assessment.high_miles:<9.1f} "
            f"{average:<11} {assessment.uncovered_miles:<14.1f} "
            f"{'YES' if assessment.is_recommended else ''}"
        )

    if len(assessments) < 3:
        typer.echo(
            f"{len(assessments)} distinct routes found; no additional suitable route found"
        )

    best = next((item for item in assessments if item.is_recommended), None)
    if best is None:
        typer.echo("No fully-covered route available")
    else:
        typer.echo(f"\nRecommended route: {assessments.index(best) + 1}")

    if verbose:
        typer.echo("\nRoute Checkpoints")
        typer.echo(
            "ETA(UTC)             Lat       Lon       Wind(mph)  Rain(in/h)  Snow(in/h)  Risk"
        )

        for checkpoint in (best or assessments[0]).checkpoints:
            wind = (
                f"{checkpoint.wind_mph:.1f}"
                if checkpoint.wind_mph is not None
                else "unknown"
            )
            rain = (
                f"{checkpoint.rain_in_hr:.3f}"
                if checkpoint.rain_in_hr is not None
                else "unknown"
            )
            snow = (
                f"{checkpoint.snow_in_hr:.3f}"
                if checkpoint.snow_in_hr is not None
                else "unknown"
            )

            typer.echo(
                f"{checkpoint.eta.strftime('%Y-%m-%d %H:%M'):<20} "
                f"{checkpoint.point.lat:<9.4f} "
                f"{checkpoint.point.lon:<9.4f} "
                f"{wind:<10} {rain:<11} {snow:<11} {checkpoint.risk.value if checkpoint.risk is not None else 'Weather unavailable'}"
            )


if __name__ == "__main__":
    app()
