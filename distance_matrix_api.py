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


def build_time_matrix(locations: list[dict], api_key: str) -> list[list[int]]:
    """Return an N×N matrix of driving durations in seconds.

    Args:
        locations: list of dicts with an 'address' key.
        api_key:   Google Maps Platform API key.

    Returns:
        matrix[i][j] = travel time in seconds from location i to location j.
        Diagonal entries are 0.  Unreachable pairs are set to 10^9.
    """
    n = len(locations)
    matrix = [[0] * n for _ in range(n)]

    addr_strings = [loc["address"] for loc in locations]

    origin_batches = _chunks(range(n), _BATCH)
    for o_batch in origin_batches:
        dest_batches = _chunks(range(n), _BATCH)
        for d_batch in dest_batches:
            origins = "|".join(addr_strings[i] for i in o_batch)
            destinations = "|".join(addr_strings[j] for j in d_batch)

            response = _call_api(origins, destinations, api_key)
            rows = response["rows"]

            for local_oi, global_oi in enumerate(o_batch):
                elements = rows[local_oi]["elements"]
                for local_di, global_di in enumerate(d_batch):
                    elem = elements[local_di]
                    if elem["status"] == "OK":
                        matrix[global_oi][global_di] = elem["duration"]["value"]
                    elif global_oi == global_di:
                        matrix[global_oi][global_di] = 0
                    else:
                        # Unreachable — use a large penalty so the solver avoids this edge
                        matrix[global_oi][global_di] = 10 ** 9

            time.sleep(_QPS_DELAY)

    return matrix


def _call_api(origins: str, destinations: str, api_key: str) -> dict:
    params = {
        "origins": origins,
        "destinations": destinations,
        "mode": "driving",
        "key": api_key,
    }
    resp = requests.get(_API_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if data["status"] != "OK":
        raise RuntimeError(f"Distance Matrix API error: {data['status']} — {data.get('error_message', '')}")
    return data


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
