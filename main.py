"""
Delivery Route Optimizer
========================
Finds the fastest driving route through a set of delivery locations using:
  - Google Distance Matrix API  (travel time between every pair of stops)
  - Google OR-Tools TSP solver  (minimise total travel time)

Usage
-----
    python main.py locations.csv --api-key YOUR_KEY

    # specify a different depot (0-based row index in the CSV)
    python main.py locations.csv --api-key YOUR_KEY --depot 2

    # custom output filenames
    python main.py locations.csv --api-key YOUR_KEY \
        --output-csv my_route.csv --output-kml my_route.kml

Input CSV format
----------------
    name,address,mobile phone
    Warehouse,123 Main St New York NY,
    Customer A,456 Oak Ave Brooklyn NY,+1-555-0101
    Customer B,789 Pine Rd Queens NY,+1-555-0202

The first row (index 0) is used as the depot by default.

Outputs
-------
  route_output.csv  — ordered stops with per-leg and cumulative travel times
  route_output.kml  — importable into Google My Maps (mymaps.google.com)
                      to visualise the complete route with numbered markers
"""

import argparse
import csv
import os
import sys

from distance_matrix_api import build_time_matrix
from geocoding import geocode_locations
from tsp_solver import solve_tsp
from output import write_route_csv, write_route_kml


def read_locations(path: str) -> list[dict]:
    """Parse a CSV with columns name, address, mobile phone into a list of dicts."""
    try:
        f_handle = open(path, newline="", encoding="utf-8")
    except FileNotFoundError:
        sys.exit(f"Input file not found: {path}")
    except PermissionError:
        sys.exit(f"Permission denied reading file: {path}")

    locations = []
    with f_handle as f:
        reader = csv.DictReader(f)
        required = {"name", "address", "mobile phone"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            sys.exit(
                f"Input CSV is missing column(s): {', '.join(sorted(missing))}\n"
                f"Required columns: name, address, mobile phone"
            )
        for row_num, row in enumerate(reader, start=2):
            name = row["name"].strip()
            address = row["address"].strip()
            if not name:
                sys.exit(f"Row {row_num}: 'name' must not be empty.")
            if not address:
                sys.exit(f"Row {row_num}: 'address' must not be empty.")
            locations.append({
                "name": name,
                "address": address,
                "mobile_phone": row["mobile phone"].strip(),
            })

    if len(locations) < 2:
        sys.exit("Need at least 2 locations (depot + 1 delivery stop).")
    return locations


def fmt_duration(seconds: int) -> str:
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    return f"{h}h {m}m" if h else f"{m}m"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Find the fastest delivery route using Google Distance Matrix + OR-Tools.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("input", help="CSV file with name,address,mobile phone columns")
    parser.add_argument(
        "--api-key",
        default=os.environ.get("GOOGLE_MAPS_API_KEY"),
        help="Google Maps API key (or set GOOGLE_MAPS_API_KEY env var)",
    )
    parser.add_argument("--depot", type=int, default=0, metavar="INDEX",
                        help="Row index of the start/end location (default: 0)")
    parser.add_argument("--output-csv", default="route_output.csv", metavar="FILE")
    parser.add_argument("--output-kml", default="route_output.kml", metavar="FILE")
    args = parser.parse_args()

    if not args.api_key:
        sys.exit("Provide --api-key or set the GOOGLE_MAPS_API_KEY environment variable.")

    # 1. Load locations
    locations = read_locations(args.input)
    n = len(locations)
    if args.depot < 0 or args.depot >= n:
        sys.exit(f"--depot {args.depot} is out of range (CSV has {n} locations, indices 0–{n-1}).")

    print(f"Loaded {n} locations  (depot = '{locations[args.depot]['name']}')")

    try:
        # 2. Geocode addresses → lat/lng (needed for KML markers)
        print("Geocoding addresses …")
        geocode_locations(locations, args.api_key)

        # 3. Build travel-time matrix via Google Distance Matrix API
        print(f"Fetching {n}×{n} travel-time matrix from Google Distance Matrix API …")
        time_matrix = build_time_matrix(locations, args.api_key)

        # 4. Solve TSP (minimise total travel time)
        print("Running OR-Tools TSP solver …")
        route, total_seconds = solve_tsp(time_matrix, depot=args.depot)

        # 5. Write outputs
        write_route_csv(locations, route, time_matrix, args.output_csv)
        write_route_kml(locations, route, args.output_kml)

    except RuntimeError as exc:
        sys.exit(f"Error: {exc}")

    # 6. Print summary
    print()
    print("─" * 50)
    print(f"Optimal route  ({fmt_duration(total_seconds)} total driving time)")
    print("─" * 50)
    for stop_num, loc_idx in enumerate(route[:-1]):
        prefix = "  START →" if stop_num == 0 else f"  {stop_num:>2}."
        print(f"{prefix}  {locations[loc_idx]['name']}")
    print(f"  → RETURN  {locations[route[-1]]['name']}")
    print("─" * 50)
    print(f"Route CSV : {args.output_csv}")
    print(f"Map KML   : {args.output_kml}")
    print("  → Import the KML at https://mymaps.google.com to view on a map")


if __name__ == "__main__":
    main()
