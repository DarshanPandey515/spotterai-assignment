import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import httpx
import pytest

from route_weather import config
from route_weather.budget import request_scope, remaining_seconds
from route_weather.errors import RequestTimeout
from route_weather.providers import http


def test_expired_budget_is_rejected():
    with patch.object(config, "REQUEST_BUDGET_SECONDS", 0.01):
        with pytest.raises(RequestTimeout), request_scope():
            time.sleep(0.02)
            remaining_seconds()


def test_slow_provider_is_cancelled_without_orphan_work():
    completed = []
    cancelled = []

    async def slow(self, *args, **kwargs):
        try:
            await asyncio.sleep(5)
            completed.append(True)
        finally:
            cancelled.append(True)

    with (
        patch.object(config, "REQUEST_BUDGET_SECONDS", 0.1),
        patch.object(httpx.AsyncClient, "get", slow),
    ):
        started = time.monotonic()
        with pytest.raises(RequestTimeout), request_scope():
            http.get_json("https://example.test", {})
        assert time.monotonic() - started < 1
    assert cancelled == [True]
    assert completed == []


def test_two_concurrent_budgets_are_isolated():
    async def slow(self, *args, **kwargs):
        await asyncio.sleep(5)

    def run():
        started = time.monotonic()
        with pytest.raises(RequestTimeout), request_scope():
            http.get_json("https://example.test", {})
        return time.monotonic() - started

    with (
        patch.object(config, "REQUEST_BUDGET_SECONDS", 0.15),
        patch.object(httpx.AsyncClient, "get", slow),
    ):
        with ThreadPoolExecutor(max_workers=4) as executor:
            elapsed = list(executor.map(lambda _: run(), range(2)))
    assert all(duration < 1 for duration in elapsed)
