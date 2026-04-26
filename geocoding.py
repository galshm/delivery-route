"""
Geocodes a list of address strings to lat/lng using the Google Geocoding API.
Used only for KML output — the Distance Matrix API accepts address strings directly.

When an address cannot be found, the Places Autocomplete API is queried to
suggest up to 3 similar addresses that Google Maps does recognise.
"""

import time
import requests

_GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
_AUTOCOMPLETE_URL = "https://maps.googleapis.com/maps/api/place/autocomplete/json"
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
                _GEOCODE_URL,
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
            suggestions = _suggest_addresses(address, api_key)
            msg = f"No location found for address: '{address}'."
            if suggestions:
                msg += "\n  Did you mean:\n" + "\n".join(f"    • {s}" for s in suggestions)
            else:
                msg += " Try adding a city, state, or postal code."
            raise RuntimeError(msg)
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


def _suggest_addresses(address: str, api_key: str) -> list[str]:
    """Return up to 3 address suggestions using the Places Autocomplete API.

    Called only when geocoding returns ZERO_RESULTS. Failures are silently
    ignored so that a suggestion error never masks the original geocoding error.
    Requires the Places API to be enabled on the same key.
    """
    try:
        resp = requests.get(
            _AUTOCOMPLETE_URL,
            params={"input": address, "types": "address", "key": api_key},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") == "OK":
            return [p["description"] for p in data.get("predictions", [])[:3]]
    except Exception:
        pass  # suggestions are best-effort; never fail the error path
    return []
