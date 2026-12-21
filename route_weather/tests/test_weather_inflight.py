from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier, Condition, Event
from unittest.mock import patch

import pytest

from route_weather.budget import request_scope
from route_weather.errors import ProviderFailure, RequestTimeout
from route_weather.models import GeoPoint
from route_weather.providers import weather
from test_weather import payload


@pytest.fixture(autouse=True)
def empty_cache():
    weather.clear_cache()
    assert not weather._inflight
    yield
    weather.clear_cache()
    assert not weather._inflight


@pytest.mark.parametrize("failure", [None, "partial", "total", "raised"])
def test_four_requests_share_batched_fetch_and_failures(failure):
    points = [GeoPoint(index / 100, 2) for index in range(81)]
    ready = Barrier(4)
    waiting = Condition()
    shared = 0

    def record(name, **fields):
        nonlocal shared
        if name == "weather_cache" and fields["shared"]:
            with waiting:
                shared += 1
                waiting.notify_all()

    def fetch(url, parameters):
        with waiting:
            assert waiting.wait_for(lambda: shared == 3, timeout=3)
        if failure == "raised":
            raise ProviderFailure("weather_failed", "Unavailable.")
        return [
            ProviderFailure("weather_failed", "Unavailable.")
            if failure == "total" or failure == "partial" and index == 0
            else [payload() for _ in params["latitude"].split(",")]
            for index, params in enumerate(parameters)
        ]

    def lookup():
        ready.wait(timeout=3)
        try:
            return weather.get_forecasts(points, datetime.now(timezone.utc))
        except ProviderFailure as error:
            return error

    with (
        patch.object(weather, "get_many_json", side_effect=fetch) as requests,
        patch.object(weather, "event", side_effect=record),
        ThreadPoolExecutor(max_workers=4) as executor,
    ):
        futures = [executor.submit(lookup) for _ in range(4)]
        results = [future.result(timeout=5) for future in futures]
    assert requests.call_count == 1
    assert [
        len(params["latitude"].split(",")) for params in requests.call_args.args[1]
    ] == [40, 40, 1]
    if failure in ("total", "raised"):
        assert all(isinstance(result, ProviderFailure) for result in results)
        assert not weather._cache
        with patch.object(weather, "get_many_json", return_value=[payload()]):
            assert weather.get_forecasts(
                points[:1], datetime.now(timezone.utc)
            ).forecasts[points[0]]
    else:
        assert all(result.forecasts == results[0].forecasts for result in results)
        assert all(
            bool(result.warnings) == (failure == "partial") for result in results
        )
        results[0].forecasts[points[-1]].clear()
        assert results[1].forecasts[points[-1]]


def test_waiter_deadline_does_not_cancel_owner_or_hold_cache_lock():
    started = Event()
    release = Event()
    point = GeoPoint(1, 2)

    def fetch(url, parameters):
        started.set()
        assert release.wait(timeout=3)
        return [payload()]

    with (
        patch.object(weather, "get_many_json", side_effect=fetch) as requests,
        ThreadPoolExecutor(max_workers=1) as executor,
    ):
        owner = executor.submit(
            weather.get_forecasts, [point], datetime.now(timezone.utc)
        )
        try:
            assert started.wait(timeout=3)
            assert weather._cache_lock.acquire(blocking=False)
            weather._cache_lock.release()
            with patch.object(weather.config, "REQUEST_BUDGET_SECONDS", 0.02):
                with pytest.raises(RequestTimeout), request_scope():
                    weather.get_forecasts([point], datetime.now(timezone.utc))
            assert not owner.done()
        finally:
            release.set()
        assert owner.result(timeout=3).forecasts[point]
        assert weather.get_forecasts([point], datetime.now(timezone.utc)).forecasts[
            point
        ]
    assert requests.call_count == 1
