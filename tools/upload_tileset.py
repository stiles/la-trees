"""Build vector tiles from the jacaranda GeoJSON and upload them to Mapbox.

Mapbox's upload service rejects the GeoJSON itself with "Invalid CSV or
GeoJSON", so the tiles are built here. A new tileset ID leaves the live map
alone until docs/app.js points to it. The layer has the same name as the ID.

Needs a secret Mapbox token in PERSONAL_MAPBOX_TILESET_ACCESS_TOKEN.

Usage:
    python tools/upload_tileset.py jacaranda_tree_locations_v5 --dry-run
    python tools/upload_tileset.py jacaranda_tree_locations_v5
"""

import argparse
import os
import sqlite3
import tempfile
import time
from pathlib import Path

import boto3
import geopandas as gpd
import requests

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "processed" / "lacounty_jacaranda_locations.geojson"
API = "https://api.mapbox.com/uploads/v1/stiles"


def build(path, name):
    trees = gpd.read_file(SOURCE)[["name", "geometry"]].to_crs("EPSG:3857")
    trees.to_file(
        path,
        driver="MVT",
        layer=name,
        engine="pyogrio",
        dataset_options={
            "FORMAT": "MBTILES",
            "NAME": name,
            "MINZOOM": 6,
            "MAXZOOM": 14,
            # Mapbox allows 500 KB per tile. GDAL drops trees from larger tiles
            "MAX_SIZE": 480_000,
            "MAX_FEATURES": 200_000,
        },
    )
    with sqlite3.connect(path) as db:
        largest = db.execute("select max(length(tile_data)) from tiles").fetchone()[0]
    print(f"{len(trees):,} trees, largest tile {largest / 1000:,.0f} KB")


def call(method, url, token, **kwargs):
    response = requests.request(method, url, params={"access_token": token}, timeout=60, **kwargs)
    if not response.ok:
        raise SystemExit(f"Mapbox returned {response.status_code}: {response.text[:300]}")
    return response.json()


def upload(path, name, token):
    staged = call("POST", f"{API}/credentials", token)
    session = boto3.Session(
        aws_access_key_id=staged["accessKeyId"],
        aws_secret_access_key=staged["secretAccessKey"],
        aws_session_token=staged["sessionToken"],
        region_name="us-east-1",
    )
    session.client("s3").upload_file(str(path), staged["bucket"], staged["key"])
    job = call("POST", API, token, json={"url": staged["url"], "tileset": f"stiles.{name}", "name": name})
    for _ in range(120):
        job = call("GET", f"{API}/{job['id']}", token)
        if job.get("error"):
            raise SystemExit(f"Mapbox error: {job['error']}")
        if job["complete"]:
            print(f"uploaded stiles.{name}")
            return
        time.sleep(5)
    raise SystemExit("Mapbox is still processing the upload after 10 minutes")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", help="tileset ID without the account name")
    parser.add_argument("--dry-run", action="store_true", help="build the tiles but don't upload")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "trees.mbtiles"
        build(path, args.name)
        if not args.dry_run:
            upload(path, args.name, os.environ["PERSONAL_MAPBOX_TILESET_ACCESS_TOKEN"])


if __name__ == "__main__":
    main()
