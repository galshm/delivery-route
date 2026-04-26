"""
Writes the optimised route to:
  - A CSV file with stop order, location details, and cumulative travel time.
  - A KML file loadable in Google My Maps (mymaps.google.com) showing
    numbered markers and a connecting route line.
"""

import csv
import xml.etree.ElementTree as ET
from xml.dom import minidom


def write_route_csv(
    locations: list[dict],
    route: list[int],
    time_matrix: list[list[int]],
    filename: str,
) -> None:
    """Write the ordered route to a CSV file.

    Columns: stop, name, address, mobile_phone, travel_time_from_prev_min, cumulative_time_min
    The first row is the depot (stop 0) with 0 travel time.
    The last row is the return to depot.
    """
    try:
        f_handle = open(filename, "w", newline="", encoding="utf-8")
    except PermissionError:
        raise RuntimeError(f"Permission denied writing route CSV: {filename}")
    except OSError as exc:
        raise RuntimeError(f"Could not write route CSV '{filename}': {exc}")

    with f_handle as f:
        writer = csv.writer(f)
        writer.writerow([
            "stop", "name", "address", "mobile_phone",
            "travel_time_from_prev_min", "cumulative_time_min",
        ])

        # route = [depot, s1, s2, ..., sN, depot]  (first and last are the depot)
        cumulative = 0
        for stop_num, loc_idx in enumerate(route):
            loc = locations[loc_idx]
            leg_seconds = 0 if stop_num == 0 else time_matrix[route[stop_num - 1]][loc_idx]
            cumulative += leg_seconds
            # Label the final depot entry as a return trip
            name = loc["name"]
            if stop_num == len(route) - 1 and stop_num > 0:
                name += " (return)"
            writer.writerow([
                stop_num,
                name,
                loc["address"],
                loc["mobile_phone"],
                round(leg_seconds / 60, 1),
                round(cumulative / 60, 1),
            ])


def write_route_kml(
    locations: list[dict],
    route: list[int],
    filename: str,
) -> None:
    """Write a KML file with numbered stop markers and a route polyline.

    Import at https://mymaps.google.com  →  Create a new map  →  Import.
    """
    kml = ET.Element("kml", xmlns="http://www.opengis.net/kml/2.2")
    doc = ET.SubElement(kml, "Document")
    ET.SubElement(doc, "name").text = "Delivery Route"

    # --- Styles ---
    _add_line_style(doc, "routeStyle", color="ff0000ff", width=3)   # blue line
    _add_icon_style(doc, "depotStyle", color="ff0000ff", scale=1.2)  # blue marker
    _add_icon_style(doc, "stopStyle", color="ff00ff00", scale=1.0)   # green marker

    # --- Stop markers ---
    for stop_num, loc_idx in enumerate(route[:-1]):  # skip duplicate depot at end
        loc = locations[loc_idx]
        is_depot = stop_num == 0
        pm = ET.SubElement(doc, "Placemark")
        ET.SubElement(pm, "name").text = f"{stop_num}: {loc['name']}"
        ET.SubElement(pm, "styleUrl").text = "#depotStyle" if is_depot else "#stopStyle"
        ET.SubElement(pm, "description").text = (
            f"Stop {stop_num}\n{loc['address']}\nPhone: {loc['mobile_phone']}"
        )
        point = ET.SubElement(pm, "Point")
        ET.SubElement(point, "coordinates").text = f"{loc['lng']},{loc['lat']},0"

    # --- Route polyline (connects stops in order, returns to depot) ---
    route_pm = ET.SubElement(doc, "Placemark")
    ET.SubElement(route_pm, "name").text = "Route"
    ET.SubElement(route_pm, "styleUrl").text = "#routeStyle"
    ls = ET.SubElement(route_pm, "LineString")
    ET.SubElement(ls, "tessellate").text = "1"
    coords = " ".join(
        f"{locations[i]['lng']},{locations[i]['lat']},0"
        for i in route  # route already ends back at depot
    )
    ET.SubElement(ls, "coordinates").text = coords

    # Pretty-print and write
    raw = ET.tostring(kml, encoding="unicode")
    pretty = minidom.parseString(raw).toprettyxml(indent="  ")
    # minidom adds an extra XML declaration line — keep only one
    lines = pretty.splitlines()
    output = "\n".join(lines[1:]) if lines[0].startswith("<?xml") else pretty

    try:
        with open(filename, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
            f.write(output)
    except PermissionError:
        raise RuntimeError(f"Permission denied writing KML file: {filename}")
    except OSError as exc:
        raise RuntimeError(f"Could not write KML file '{filename}': {exc}")


# ── KML style helpers ──────────────────────────────────────────────────────────

def _add_line_style(parent, style_id: str, color: str, width: int) -> None:
    style = ET.SubElement(parent, "Style", id=style_id)
    ls = ET.SubElement(style, "LineStyle")
    ET.SubElement(ls, "color").text = color
    ET.SubElement(ls, "width").text = str(width)


def _add_icon_style(parent, style_id: str, color: str, scale: float) -> None:
    style = ET.SubElement(parent, "Style", id=style_id)
    icon_style = ET.SubElement(style, "IconStyle")
    ET.SubElement(icon_style, "color").text = color
    ET.SubElement(icon_style, "scale").text = str(scale)
