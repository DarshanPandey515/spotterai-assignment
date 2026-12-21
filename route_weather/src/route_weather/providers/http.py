import asyncio
import time
from urllib.parse import urlsplit

import httpx

from route_weather import config
from route_weather.timing import event
from route_weather.budget import remaining_seconds, check_budget
from route_weather.errors import ProviderFailure, RequestTimeout


async def _fetch(client, url, params):
    allowance = min(config.PROVIDER_TIMEOUT_SECONDS, remaining_seconds())
    started = time.monotonic()
    status = None
    try:
        async with asyncio.timeout(allowance):
            response = await client.get(url, params=params, timeout=allowance)
            status = response.status_code
            response.raise_for_status()
            result = response.json()
            check_budget()
            return result
    except (TimeoutError, httpx.TimeoutException):
        raise RequestTimeout(
            "provider_timeout", "An upstream provider timed out."
        ) from None
    except (httpx.HTTPError, ValueError):
        raise ProviderFailure(
            "provider_failed", "An upstream provider returned an invalid response."
        ) from None

    finally:
        event(
            "provider_http",
            host=urlsplit(url).hostname,
            status=status,
            seconds=round(time.monotonic() - started, 4),
            locations=len(str(params.get("latitude", "")).split(","))
            if "latitude" in params
            else None,
        )


async def _fetch_many(url, parameters):
    semaphore = asyncio.Semaphore(config.WEATHER_CONCURRENCY)
    async with httpx.AsyncClient() as client:

        async def fetch_one(params):
            async with semaphore:
                return await _fetch(client, url, params)

        return await asyncio.gather(
            *(fetch_one(params) for params in parameters), return_exceptions=True
        )


def get_many_json(url: str, parameters: list[dict]) -> list:
    return asyncio.run(_fetch_many(url, parameters))


def get_json(url: str, params: dict):
    result = get_many_json(url, [params])[0]
    if isinstance(result, Exception):
        raise result
    return result
