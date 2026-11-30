"""Require both sites and their shared database to respond."""

from urllib.request import urlopen

for port in (8000, 8001):
    with urlopen(f"http://127.0.0.1:{port}/staff/", timeout=2) as response:
        if response.status != 200:
            raise SystemExit(1)
