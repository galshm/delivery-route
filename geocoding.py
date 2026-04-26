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
        RuntimeError: if any address cannot be geocoded or the API is unreachable.
    """
    for loc in locations:
        address = loc["address"]
        try:
            resp = requests.get(
                _API_URL,
                params={"address": address, "key": api_key},
                timeout=10,
            )
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            raise RuntimeError(
                f"Geocoding request timed out for address: '{address}'. "
                "Check your internet connection and try again."
            )
        except requests.exceptions.ConnectionError:
            raise RuntimeError(
                "Could not connect to the Google Geocoding API. "
                "Check your internet connection."
            )
        except requests.exceptions.HTTPError as exc:
            raise RuntimeError(
                f"Geocoding API returned HTTP {exc.response.status_code} "
                f"for address '{address}'. Verify your API key is valid and "
                "the Geocoding API is enabled in Google Cloud Console."
            )

        data = resp.json()
        status = data.get("status")

        if status == "OK" and data.get("results"):
            coords = data["results"][0]["geometry"]["location"]
            loc["lat"] = coords["lat"]
            loc["lng"] = coords["lng"]
        elif status == "ZERO_RESULTS":
            raise RuntimeError(
                f"No location found for address: '{address}'. "
                "Try adding a city, state, or postal code."
            )
        elif status == "REQUEST_DENIED":
            raise RuntimeError(
                "Geocoding API request denied. "
                "Verify your API key is correct and the Geocoding API is enabled."
            )
        elif status == "OVER_DAILY_LIMIT" or status == "OVER_QUERY_LIMIT":
            raise RuntimeError(
                "Geocoding API quota exceeded. "
                "Enable billing in Google Cloud Console or wait until the quota resets."
            )
        elif status == "INVALID_REQUEST":
            raise RuntimeError(
                f"Geocoding API rejected the address '{address}' as invalid."
            )
        else:
            raise RuntimeError(
                f"Geocoding failed for '{address}': "
                f"{status} — {data.get('error_message', 'no details provided')}"
            )

        time.sleep(_QPS_DELAY)
