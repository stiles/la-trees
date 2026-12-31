"""Build the small data files used by the jacaranda map in docs/.

Reads the published jacaranda GeoJSON and writes:

- docs/data/places.json: tree count, region, extent and center for each place
- docs/data/trees.bin: every tree location as little-endian uint16 pairs
  (longitude, latitude) scaled to the bounds stored in places.json. Precision
  is about 2 meters. The page uses it to find the closest tree to a point.

Usage: python tools/build_map_data.py [path-or-url]
"""

import json
import struct
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

SOURCE = "https://stilesdata.com/jacarandas/lacounty_jacaranda_locations.geojson"
CENTERS = "https://stilesdata.com/la/la_county_hoods.geojson"
OUT = Path(__file__).resolve().parent.parent / "docs" / "data"

KINDS = {
    "standalone city": "City",
    "neighborhood in Los Angeles": "Los Angeles neighborhood",
    "unincorporated place in Los Angeles County": "Unincorporated area",
}


def load(source):
    if source.startswith("http"):
        with urllib.request.urlopen(source) as response:
            return json.load(response)
    return json.loads(Path(source).read_text())


def trimmed_extent(values):
    """Return the 2nd and 98th percentiles so outliers don't widen the view."""
    values = sorted(values)
    last = len(values) - 1
    return values[round(last * 0.02)], values[round(last * 0.98)]


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else SOURCE
    trees = {}
    for feature in load(source)["features"]:
        lon, lat = feature["geometry"]["coordinates"][:2]
        trees[(lon, lat)] = feature["properties"]

    lons = [lon for lon, _ in trees]
    lats = [lat for _, lat in trees]
    west, south, east, north = min(lons), min(lats), max(lons), max(lats)

    groups = defaultdict(list)
    for point, props in trees.items():
        groups[props["name"]].append((point, props))

    centers = {
        f["properties"]["name"]: [round(v, 5) for v in f["geometry"]["coordinates"][:2]]
        for f in load(CENTERS)["features"]
    }

    places = []
    for name, members in groups.items():
        props = members[0][1]
        x0, x1 = trimmed_extent([p[0] for p, _ in members])
        y0, y1 = trimmed_extent([p[1] for p, _ in members])
        places.append(
            {
                "name": name,
                "kind": KINDS[props["type_desc"]],
                "region": props["region_desc"],
                "count": len(members),
                "bounds": [round(v, 5) for v in (x0, y0, x1, y1)],
                "center": centers.get(name),
            }
        )
    places.sort(key=lambda p: (-p["count"], p["name"]))

    OUT.mkdir(parents=True, exist_ok=True)
    payload = {
        "total": len(trees),
        "bounds": [west, south, east, north],
        "places": places,
    }
    (OUT / "places.json").write_text(json.dumps(payload, separators=(",", ":")))

    with open(OUT / "trees.bin", "wb") as f:
        for lon, lat in trees:
            x = round((lon - west) / (east - west) * 65535)
            y = round((lat - south) / (north - south) * 65535)
            f.write(struct.pack("<HH", x, y))

    print(f"{len(trees):,} trees in {len(places)} places")


if __name__ == "__main__":
    main()
