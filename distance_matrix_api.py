"""
Fetches an N×N travel-time matrix (seconds) from the Google Distance Matrix API.

The API allows at most 25 origins × 25 destinations per request (625 elements).
For larger location sets the matrix is built by tiling 25×25 sub-requests.
"""

import time
import requests

_API_URL = "https://maps.googleapis.com/maps/api/distancematrix/json"
_BATCH = 25          # API hard limit per request dimension
_QPS_DELAY = 0.1     # seconds between requests to stay under rate limits
_UNREACHABLE = 10 ** 9


def build_time_matrix(locations: list[dict], api_key: str) -> list[list[int]]:
    """Return an N×N matrix of driving durations in seconds.

    Args:
        locations: list of dicts with an 'address' key.
        api_key:   Google Maps Platform API key.

    Returns:
        matrix[i][j] = travel time in seconds from location i to location j.
        Diagonal entries are 0.  Unreachable pairs are set to 10^9.

    Raises:
        RuntimeError: on API errors or network failures.
    """
    n = len(locations)
    matrix = [[0] * n for _ in range(n)]
    addr_strings = [loc["address"] for loc in locations]

    for o_batch in _chunks(range(n), _BATCH):
        for d_batch in _chunks(range(n), _BATCH):
            origins = "|".join(addr_strings[i] for i in o_batch)
            destinations = "|".join(addr_strings[j] for j in d_batch)

            response = _call_api(origins, destinations, api_key)
            rows = response["rows"]

            if len(rows) != len(o_batch):
                raise RuntimeError(
                    f"Distance Matrix API returned {len(rows)} rows "
                    f"but expected {len(o_batch)}. Response may be malformed."
                )

            for local_oi, global_oi in enumerate(o_batch):
                elements = rows[local_oi]["elements"]
                if len(elements) != len(d_batch):
                    raise RuntimeError(
                        f"Distance Matrix API returned {len(elements)} elements "
                        f"in row {local_oi} but expected {len(d_batch)}."
                    )
                for local_di, global_di in enumerate(d_batch):
                    elem = elements[local_di]
                    if elem["status"] == "OK":
                        matrix[global_oi][global_di] = elem["duration"]["value"]
                    elif global_oi == global_di:
                        matrix[global_oi][global_di] = 0
                    else:
                        # Unreachable pair — large penalty so the solver avoids this edge
                        matrix[global_oi][global_di] = _UNREACHABLE

            time.sleep(_QPS_DELAY)

    _warn_unreachable(matrix, locations)
    return matrix


def _call_api(origins: str, destinations: str, api_key: str) -> dict:
    try:
        resp = requests.get(_API_URL, params={
            "origins": origins,
            "destinations": destinations,
            "mode": "driving",
            "key": api_key,
        }, timeout=30)
        resp.raise_for_status()
    except requests.exceptions.Timeout:
        raise RuntimeError(
            "Distance Matrix API request timed out. "
            "Check your internet connection and try again."
        )
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "Could not connect to the Google Distance Matrix API. "
            "Check your internet connection."
        )
    except requests.exceptions.HTTPError as exc:
        raise RuntimeError(
            f"Distance Matrix API returned HTTP {exc.response.status_code}. "
            "Verify your API key is valid and the Distance Matrix API is enabled "
            "in Google Cloud Console."
        )

    data = resp.json()
    status = data.get("status")

    if status == "OK":
        return data
    elif status == "REQUEST_DENIED":
        raise RuntimeError(
            "Distance Matrix API request denied. "
            "Verify your API key is correct and the Distance Matrix API is enabled."
        )
    elif status == "OVER_DAILY_LIMIT" or status == "OVER_QUERY_LIMIT":
        raise RuntimeError(
            "Distance Matrix API quota exceeded. "
            "Enable billing in Google Cloud Console or wait until the quota resets."
        )
    elif status == "INVALID_REQUEST":
        raise RuntimeError(
            "Distance Matrix API rejected the request as invalid. "
            "Check that all addresses are non-empty and well-formed."
        )
    else:
        raise RuntimeError(
            f"Distance Matrix API error: {status} — "
            f"{data.get('error_message', 'no details provided')}"
        )


def _warn_unreachable(matrix: list[list[int]], locations: list[dict]) -> None:
    """Print a warning for any location that cannot be reached from or to any other."""
    n = len(matrix)
    for i in range(n):
        if all(matrix[i][j] == _UNREACHABLE for j in range(n) if j != i):
            print(
                f"  WARNING: No drivable route FROM '{locations[i]['name']}' "
                "to any other location. Check the address."
            )
        if all(matrix[j][i] == _UNREACHABLE for j in range(n) if j != i):
            print(
                f"  WARNING: No drivable route TO '{locations[i]['name']}' "
                "from any other location. Check the address."
            )


def _chunks(iterable, size: int):
    """Yield successive fixed-size slices of iterable as lists."""
    buf = []
    for item in iterable:
        buf.append(item)
        if len(buf) == size:
            yield buf
            buf = []
    if buf:
        yield buf
