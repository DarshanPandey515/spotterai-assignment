import asyncio
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from route_weather import timing
from route_weather.errors import ProviderFailure
from route_weather.providers.http import _fetch


def test_provider_debug_log_records_status_without_credentials():
    url = "https://provider.test/private-location"
    client = AsyncMock()
    client.get.return_value = httpx.Response(429, request=httpx.Request("GET", url))
    with patch.object(timing.logger, "debug") as log:
        with pytest.raises(ProviderFailure), timing.stage("trip"):
            asyncio.run(_fetch(client, url, {"access_token": "private-token"}))
    messages = [call.args[0] % call.args[1:] for call in log.call_args_list]
    assert any("429" in message and "provider.test" in message for message in messages)
    assert any("outcome=ProviderFailure" in message for message in messages)
    assert all(
        "private-token" not in message and "private-location" not in message
        for message in messages
    )
    assert timing._trace.get() is None
