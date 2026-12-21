import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_SERVER_TESTS") != "1",
    reason="Set RUN_SERVER_TESTS=1 for the local Gunicorn/provider integration test",
)


class ProviderHandler(BaseHTTPRequestHandler):
    delay = 0.05

    def log_message(self, *args):
        pass

    def do_GET(self):
        time.sleep(self.delay)
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        if "/geocoding/" in parsed.path:
            payload = {"features": [{"center": [-87, 41]}]}
        elif "/directions/" in parsed.path:
            payload = {
                "routes": [
                    {
                        "geometry": {
                            "coordinates": [[-87, 41], [-86.5, 41 + offset], [-86, 41]]
                        },
                        "distance": 100000,
                        "duration": 3600,
                    }
                    for offset in (0, 0.2, -0.2)
                ]
            }
        else:
            count = len(query["latitude"][0].split(","))
            start = datetime.now(timezone.utc).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            hours = 24 * int(query.get("forecast_days", [3])[0])
            item = {
                "hourly_units": {
                    "time": "unixtime",
                    "wind_speed_10m": "mp/h",
                    "rain": "inch",
                    "showers": "inch",
                    "snowfall": "inch",
                },
                "hourly": {
                    "time": [
                        int((start + timedelta(hours=hour)).timestamp())
                        for hour in range(hours)
                    ],
                    "wind_speed_10m": [5] * hours,
                    "rain": [0] * hours,
                    "showers": [0] * hours,
                    "snowfall": [0] * hours,
                },
            }
            payload = [item for _ in range(count)] if count > 1 else item
        body = json.dumps(payload).encode()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@pytest.mark.parametrize("delay,expected", [(0.05, 200), (8, 504)])
def test_two_requests_one_worker_four_threads(delay, expected):
    ProviderHandler.delay = delay
    provider = ThreadingHTTPServer(("127.0.0.1", 0), ProviderHandler)
    threading.Thread(target=provider.serve_forever, daemon=True).start()
    root = Path(__file__).resolve().parents[2]
    port = free_port()
    provider_url = f"http://127.0.0.1:{provider.server_port}"
    env = {
        **os.environ,
        "MAPBOX_BASE_URL": provider_url,
        "OPEN_METEO_BASE_URL": provider_url,
        "MAPBOX_ACCESS_TOKEN": "test",
        "OPEN_METEO_API_KEY": "",
        "ALLOWED_HOSTS": "127.0.0.1",
        "DEBUG": "False",
        "REQUEST_BUDGET_SECONDS": "25",
        "PROVIDER_TIMEOUT_SECONDS": "10",
    }
    process = subprocess.Popen(
        [
            str(root / ".venv/bin/gunicorn"),
            "backend.config.wsgi:application",
            "--bind",
            f"127.0.0.1:{port}",
            "--workers",
            "1",
            "--threads",
            "4",
            "--timeout",
            "60",
        ],
        cwd=root,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 10
        while True:
            try:
                if httpx.get(base + "/health/", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if time.monotonic() > deadline:
                pytest.fail("Gunicorn did not become ready")
            time.sleep(0.05)
        request = {
            "origin": "a",
            "destination": "b",
            "departure_at": (
                datetime.now(timezone.utc) + timedelta(hours=1)
            ).isoformat(),
            "load_lb": 1000,
            "interval_miles": 25,
        }

        def submit(_):
            started = time.monotonic()
            response = httpx.post(base + "/api/trips/", json=request, timeout=35)
            return response.status_code, time.monotonic() - started, response.json()

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(submit, range(2)))
        assert [status for status, _, _ in results] == [expected, expected], results
        assert all(elapsed < 26 for _, elapsed, _ in results), results
        print(
            {
                "provider_delay_seconds": delay,
                "responses": [
                    (status, round(elapsed, 3)) for status, elapsed, _ in results
                ],
            }
        )
    finally:
        process.terminate()
        process.wait(timeout=10)
        provider.shutdown()
        provider.server_close()
