"""
Geocodes a list of address strings to lat/lng using the Google Geocoding API.
Used only for KML output — the Distance Matrix API accepts address strings directly.
"""

import time
import requests

_API_URL = "https://maps.googleapis.com/maps/api/geocode/json"
_QPS_DELAY = 0.05   # stay well under the 50 QPS free-tier limit


def geocode_locations(locations: list[dict], api_key: str) -> None:
    """Add 'lat' and 'lng' keys to each location dict in-place.

    Args:
        locations: list of dicts that must contain an 'address' key.
        api_key:   Google Maps Platform API key.

    Raises:
        RuntimeError: if any address cannot be geocoded.
    """
    for loc in locations:
        params = {"address": loc["address"], "key": api_key}
        resp = requests.get(_API_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        if data["status"] != "OK" or not data["results"]:
            raise RuntimeError(
                f"Could not geocode address '{loc['address']}': "
                f"{data['status']} — {data.get('error_message', 'no results')}"
            )

        coords = data["results"][0]["geometry"]["location"]
        loc["lat"] = coords["lat"]
        loc["lng"] = coords["lng"]
        time.sleep(_QPS_DELAY)
