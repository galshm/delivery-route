# Delivery Route Optimizer — Design Document

## 1. Purpose

This tool finds the fastest driving route through a set of delivery stops.
Given a list of locations (names, street addresses, and phone numbers), it
builds a real-world travel-time matrix via the Google Distance Matrix API, then
solves a Travelling Salesperson Problem (TSP) with Google OR-Tools to produce
an optimal visiting order. Outputs are a route CSV for the driver and a KML
file that can be imported into Google My Maps.

---

## 2. High-Level Architecture

```
locations_sample.csv
        │
        ▼
   main.py  ──────────────────────────────────────────────────────────┐
        │                                                              │
        │  1. read_locations()                                         │
        │     Parse name / address / mobile phone from input CSV       │
        │                                                              │
        │  2. geocode_locations()          ← geocoding.py             │
        │     Resolve each address to lat/lng                          │
        │     (Google Geocoding API, one call per address)             │
        │                                                              │
        │  3. build_time_matrix()          ← distance_matrix_api.py   │
        │     Build N×N driving-time matrix                            │
        │     (Google Distance Matrix API, batched 25×25)              │
        │                                                              │
        │  4. solve_tsp()                  ← tsp_solver.py            │
        │     Find minimum-time route                                  │
        │     (OR-Tools, PATH_CHEAPEST_ARC + Guided Local Search)      │
        │                                                              │
        │  5. write_route_csv()            ← output.py                │
        │     Ordered stops with per-leg and cumulative times          │
        │                                                              │
        │  6. write_route_kml()            ← output.py                │
        └─────────────────────────────────────────────────────────────┘
             Numbered markers + route polyline for Google My Maps
```

---

## 3. Module Descriptions

### `main.py`
Entry point and orchestrator. Handles CLI argument parsing, calls each stage in
order, and prints a human-readable summary to stdout. Contains `read_locations`,
which parses the input CSV and validates that the required columns are present.

### `geocoding.py`
Wraps the Google Geocoding API. Called once per address to resolve a street
address string to `(lat, lng)` coordinates. These coordinates are added to each
location dict in-place and are used only for KML output — the Distance Matrix
API does not require them.

### `distance_matrix_api.py`
Builds the N×N travel-time matrix by querying the Google Distance Matrix API
with address strings. Because the API limits each request to 25 origins ×
25 destinations (625 elements), requests are tiled automatically for larger
location sets. Returns durations in whole seconds.

### `tsp_solver.py`
Wraps OR-Tools `RoutingModel`. Creates a single-vehicle TSP where the arc cost
is travel time in seconds. Uses `PATH_CHEAPEST_ARC` to generate a greedy
initial solution, then applies `GUIDED_LOCAL_SEARCH` metaheuristic for up to
30 seconds to improve it. Returns an ordered list of location indices (beginning
and ending at the depot) and the total route time in seconds.

### `output.py`
Contains two writers:
- `write_route_csv` — ordered stops with address, phone, per-leg time, and
  cumulative time.
- `write_route_kml` — KML document with a numbered `Placemark` for every stop
  (blue for depot, green for deliveries) and a `LineString` connecting them in
  route order.

---

## 4. Data Flow

### Location dict (internal representation)

After `read_locations`:
```python
{
    "name":         str,   # free-text label
    "address":      str,   # full street address passed to APIs
    "mobile_phone": str,   # carried through to output unchanged
}
```

After `geocode_locations` adds coordinates:
```python
{
    "name":         str,
    "address":      str,
    "mobile_phone": str,
    "lat":          float, # WGS-84 latitude
    "lng":          float, # WGS-84 longitude
}
```

### Time matrix

`time_matrix[i][j]` = driving duration in seconds from location `i` to
location `j`. Diagonal entries are 0. Pairs that the API reports as
unreachable are set to `10⁹` (a large penalty that the solver will avoid).

### Route list

`solve_tsp` returns `route = [depot, s₁, s₂, …, sₙ, depot]` — a list of
location indices in visiting order. The depot appears as both the first and
last element.

---

## 5. External APIs

### Google Geocoding API
- **Endpoint:** `https://maps.googleapis.com/maps/api/geocode/json`
- **Purpose:** Convert address strings to lat/lng for KML markers.
- **Call pattern:** One request per location, sequential with a 50 ms delay.
- **Relevant field:** `results[0].geometry.location.{lat,lng}`

### Google Distance Matrix API
- **Endpoint:** `https://maps.googleapis.com/maps/api/distancematrix/json`
- **Purpose:** Real-world driving duration between every pair of locations.
- **Call pattern:** Tiled 25×25 batches with a 100 ms inter-request delay.
- **Relevant field:** `rows[i].elements[j].duration.value` (seconds)
- **Mode:** `driving` (hardcoded; change in `_call_api` if needed)

Both APIs share the same key. The key requires the **Geocoding API** and
**Distance Matrix API** to be enabled in Google Cloud Console.

---

## 6. Optimization Algorithm

The TSP is formulated as a single-vehicle routing problem:

| Parameter | Value |
|-----------|-------|
| Vehicles | 1 |
| Depot | Configurable (default: index 0) |
| Arc cost | Travel time in seconds |
| First solution | `PATH_CHEAPEST_ARC` — greedy nearest-arc |
| Improvement | `GUIDED_LOCAL_SEARCH` metaheuristic |
| Time limit | 30 seconds |

OR-Tools works with integers internally. Duration values from the Distance
Matrix API are already whole seconds, so no scaling is needed.

`PATH_CHEAPEST_ARC` builds the initial route by always extending with the
cheapest (fastest) unvisited arc. `GUIDED_LOCAL_SEARCH` then perturbs and
re-optimizes repeatedly within the time limit, escaping local optima by
penalizing frequently used arcs.

---

## 7. API Request Budget

For a route with **N** stops (including the depot):

| Step | Requests | Elements |
|------|----------|----------|
| Geocoding | N | N |
| Distance Matrix | ⌈N/25⌉² | N² |

**Example — 8 stops:** 8 geocoding calls + 1 distance matrix call (64 elements).  
**Example — 50 stops:** 50 geocoding calls + 4 distance matrix calls (2,500 elements).

Google Maps Platform pricing applies per element for the Distance Matrix API
and per request for the Geocoding API. Check current rates in the Google Cloud
Console before running large batches.

---

## 8. Known Limitations

- **Single vehicle only.** For multi-vehicle routing (VRP), the OR-Tools
  `RoutingModel` supports multiple vehicles but `tsp_solver.py` would need to
  be extended.
- **No time windows.** Delivery time constraints ("arrive between 9–11 am")
  are not modelled. OR-Tools supports time-window constraints but they are
  not wired up here.
- **Straight-line KML polyline.** The KML `LineString` connects stops in a
  straight line, not along actual roads. For road-following polylines, the
  Directions API (separate endpoint, additional cost) would be required.
- **No traffic.** The Distance Matrix API `duration` field uses historical
  average times. Real-time traffic data (`duration_in_traffic`) requires a
  Premium plan or Routes API and a `departure_time` parameter.
- **Address geocoding quality.** Ambiguous or misspelled addresses may geocode
  to unexpected locations. The first result returned by the Geocoding API is
  used without disambiguation.
- **API element limit.** The Distance Matrix API free tier allows 100 elements
  per day. For production use, billing must be enabled in Google Cloud Console.
