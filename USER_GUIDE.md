# Delivery Route Optimizer — User Guide

## Overview

This tool reads a list of delivery stops from a CSV file, calculates real-world
driving times between every pair of stops using the Google Maps API, and then
finds the fastest possible visiting order. It produces two output files: a route
CSV for the driver and a KML map file for Google My Maps.

---

## Prerequisites

| Requirement | Details |
|-------------|---------|
| Python | 3.10 or newer |
| Google Maps API key | Must have **Geocoding API** and **Distance Matrix API** enabled |
| Internet connection | Required for API calls |

---

## Installation

**1. Install Python dependencies**

```bash
pip install -r requirements.txt
```

This installs `ortools` (route solver) and `requests` (HTTP client).

**2. Get a Google Maps API key**

- Go to [Google Cloud Console](https://console.cloud.google.com/)
- Create a project (or select an existing one)
- Navigate to **APIs & Services → Library**
- Enable **Geocoding API** and **Distance Matrix API**
- Navigate to **APIs & Services → Credentials → Create Credentials → API key**
- Copy the key — you will pass it to the tool via `--api-key` or an
  environment variable

---

## Input File Format

Create a CSV file with exactly these three column headers:

```
name,address,mobile phone
```

| Column | Required | Description |
|--------|----------|-------------|
| `name` | Yes | A short label for the location (shown in outputs) |
| `address` | Yes | Full street address including city, state, and postal code |
| `mobile phone` | Yes | Driver's contact number for the customer (passed through to output; may be left blank) |

**Rules:**
- The **first row** is treated as the depot (start and end point of the route).
  This is typically your warehouse or dispatch location.
- Every other row is a delivery stop.
- At least **2 rows** are required (depot + 1 delivery stop).
- The `mobile phone` column may be empty for the depot.

**Example — `locations_sample.csv`:**

```csv
name,address,mobile phone
Warehouse (Depot),1 Holt Ave New York NY 10001,
Times Square,Broadway & W 46th St New York NY 10036,+1-555-0101
Brooklyn Bridge,Brooklyn Bridge New York NY 10038,+1-555-0102
Central Park,Central Park New York NY 10024,+1-555-0103
JFK Airport,JFK Airport Queens NY 11430,+1-555-0104
```

> **Tip:** Use complete addresses (street number, street name, city, state, ZIP)
> for best geocoding accuracy. Vague addresses like "Central Park" work for
> landmarks but may resolve unexpectedly for residential streets.

---

## Running the Tool

**Basic usage:**

```bash
python main.py locations.csv --api-key YOUR_GOOGLE_MAPS_KEY
```

**Using an environment variable for the key** (avoids typing it on every run):

```bash
# Windows (Command Prompt)
set GOOGLE_MAPS_API_KEY=YOUR_KEY
python main.py locations.csv

# Windows (PowerShell)
$env:GOOGLE_MAPS_API_KEY = "YOUR_KEY"
python main.py locations.csv

# macOS / Linux
export GOOGLE_MAPS_API_KEY=YOUR_KEY
python main.py locations.csv
```

### All Options

```
python main.py <input> [--api-key KEY] [--depot INDEX]
               [--output-csv FILE] [--output-kml FILE]
```

| Option | Default | Description |
|--------|---------|-------------|
| `input` | *(required)* | Path to the input CSV file |
| `--api-key` | `GOOGLE_MAPS_API_KEY` env var | Google Maps API key |
| `--depot` | `0` | Row index (0-based) of the start/end location |
| `--output-csv` | `route_output.csv` | Path for the route CSV output |
| `--output-kml` | `route_output.kml` | Path for the KML map output |

**Example — custom depot and output files:**

```bash
python main.py deliveries.csv --api-key YOUR_KEY --depot 3 \
    --output-csv todays_route.csv --output-kml todays_route.kml
```

---

## What the Tool Does (Step by Step)

When you run the tool it prints progress for each stage:

```
Loaded 8 locations  (depot = 'Warehouse (Depot)')
Geocoding addresses …
Fetching 8×8 travel-time matrix from Google Distance Matrix API …
Running OR-Tools TSP solver …

──────────────────────────────────────────────────
Optimal route  (1h 23m total driving time)
──────────────────────────────────────────────────
  START →  Warehouse (Depot)
   1.  JFK Airport
   2.  Coney Island
   3.  Brooklyn Bridge
   4.  Times Square
   5.  Central Park
   6.  Yankee Stadium
   7.  Newark Penn Station
  → RETURN  Warehouse (Depot)
──────────────────────────────────────────────────
Route CSV : route_output.csv
Map KML   : route_output.kml
  → Import the KML at https://mymaps.google.com to view on a map
```

---

## Output Files

### Route CSV (`route_output.csv`)

A table of stops in driving order, with travel times for each leg.

| Column | Description |
|--------|-------------|
| `stop` | Stop number (0 = depot, last = return to depot) |
| `name` | Location name from input |
| `address` | Full address from input |
| `mobile_phone` | Phone number from input |
| `travel_time_from_prev_min` | Driving time from the previous stop (minutes) |
| `cumulative_time_min` | Total driving time from the depot so far (minutes) |

**Example output:**

```csv
stop,name,address,mobile_phone,travel_time_from_prev_min,cumulative_time_min
0,Warehouse (Depot),1 Holt Ave New York NY 10001,,0.0,0.0
1,JFK Airport,JFK Airport Queens NY 11430,+1-555-0104,28.5,28.5
2,Coney Island,1000 Surf Ave Brooklyn NY 11224,+1-555-0105,22.1,50.6
...
8,Warehouse (Depot) (return),1 Holt Ave New York NY 10001,,18.3,83.2
```

> Travel times are driving durations from the Google Distance Matrix API
> (historical averages, no real-time traffic).

### KML Map File (`route_output.kml`)

A standard KML file containing:
- A **blue marker** for the depot
- **Green numbered markers** for each delivery stop
- A **blue line** connecting all stops in route order (returns to depot)

The marker description for each stop shows the address and phone number.

> **Note:** The connecting line follows straight-line paths between stops, not
> actual roads. For road-following navigation, use the Google Maps URL method
> described below.

---

## Viewing the Route on Google Maps

### Option A — Import the KML into Google My Maps (recommended)

1. Go to [mymaps.google.com](https://mymaps.google.com)
2. Click **Create a new map**
3. Click **Import** in the left panel
4. Upload `route_output.kml`
5. All markers and the route line appear on the map

This gives you a shareable, editable map you can send to the driver.

### Option B — Turn-by-turn navigation with Google Maps

For actual road navigation, open Google Maps and enter the stops in the order
shown in `route_output.csv`:

1. Open [maps.google.com](https://maps.google.com) on your phone or browser
2. Search for the first stop address and tap **Directions**
3. Tap the `+` button to add more stops, entering each address in order
4. Tap **Start** for live turn-by-turn navigation

---

## Troubleshooting

### "Input CSV must have columns: address, mobile phone, name"
Your CSV header does not exactly match the required format. Check for:
- Incorrect column names (e.g. `phone` instead of `mobile phone`)
- Extra spaces or different capitalisation
- The file was saved without a header row

### "Could not geocode address '…'"
The Geocoding API could not resolve the address. Try:
- Adding more detail (city, state, ZIP code)
- Checking for typos
- Testing the address directly at [maps.google.com](https://maps.google.com)

### "Distance Matrix API error: REQUEST_DENIED"
Your API key is invalid or the Distance Matrix API is not enabled for it.
- Verify the key in Google Cloud Console
- Confirm **Distance Matrix API** is enabled under APIs & Services → Library

### "Distance Matrix API error: OVER_DAILY_LIMIT"
You have exceeded the free tier quota (100 elements/day without billing).
Enable billing in Google Cloud Console to increase limits.

### "OR-Tools could not find a feasible solution"
This should not happen for a valid time matrix. If it does:
- Check that no address returned an unreachable pair (all `10⁹` in a row)
- Confirm all addresses are in drivable locations

### The KML markers appear in the wrong place
The Geocoding API resolved an address ambiguously. Use the full address
including street number, city, and postal code to improve accuracy.

---

## API Cost Reference

| API | Billing unit | Free tier |
|-----|-------------|-----------|
| Geocoding API | Per request | $200/month credit (~40,000 requests) |
| Distance Matrix API | Per element (origin-destination pair) | $200/month credit (~16,667 elements) |

For 8 stops: 8 geocoding requests + 64 Distance Matrix elements — well within
the free tier. For 50 stops: 50 requests + 2,500 elements — still within the
free tier. Billing must be enabled in Google Cloud Console even to use the free
credit.

Full pricing: [Google Maps Platform Pricing](https://mapsplatform.google.com/pricing/)
