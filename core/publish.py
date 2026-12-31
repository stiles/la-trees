"""Upload the current version of a place to S3.

Reads data/current/<slug>.parquet, which core.update writes only after its
checks pass. A dated copy goes up first, then the files at the stable URLs.

Usage:
    python -m core.publish los-angeles --dry-run
    python -m core.publish los-angeles
"""

import argparse
import json
import tempfile
import zipfile
from pathlib import Path

import geopandas as gpd

from .update import CURRENT, load_yaml

# File names and fields that existing links and notebooks expect
LA_NAMES = {"source_id": "site_id", "species_raw": "tree_common"}


def zip_folder(folder, path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(folder.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(folder))


def export_los_angeles(trees, folder):
    """Write the GeoJSON, shapefile and geodatabase already linked in the README."""
    frame = trees.rename(columns=LA_NAMES)[["site_id", "tree_common", "geometry"]]
    frame["site_id"] = frame["site_id"].astype("int64")
    geojson = folder / "la_street_trees_latlon.geojson"
    frame.to_file(geojson, driver="GeoJSON")
    files = [geojson]
    for kind, driver, name in (
        ("shp", "ESRI Shapefile", "la_street_trees.shp"),
        ("gdb", "OpenFileGDB", "la_street_trees.gdb"),
    ):
        work = folder / kind
        work.mkdir()
        frame.to_file(work / name, driver=driver)
        path = folder / f"la_street_trees_{kind}.zip"
        zip_folder(work, path)
        files.append(path)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("slug")
    parser.add_argument("--dry-run", action="store_true", help="build the files but don't upload")
    args = parser.parse_args()

    parquet = CURRENT / f"{args.slug}.parquet"
    report = json.loads((CURRENT / f"{args.slug}.json").read_text())
    s3 = load_yaml("settings.yaml")["s3"]
    prefix = f"{s3['prefix']}/{args.slug}"

    with tempfile.TemporaryDirectory() as temporary:
        uploads = [
            (parquet, f"{prefix}/archive/{report['collected_date']}.parquet"),
            (parquet, f"{prefix}/{args.slug}.parquet"),
        ]
        if args.slug == "los-angeles":
            # The existing folder and the slug are both "los-angeles"
            files = export_los_angeles(gpd.read_parquet(parquet), Path(temporary))
            uploads += [(f, f"{prefix}/{f.name}") for f in files]

        client = None
        if not args.dry_run:
            import boto3

            client = boto3.Session(profile_name=s3["profile"]).client("s3")
        for path, key in uploads:
            size = path.stat().st_size / 1e6
            if client:
                client.upload_file(str(path), s3["bucket"], key)
            print(f"{'uploaded' if client else 'would upload'} {size:,.1f} MB to s3://{s3['bucket']}/{key}")


if __name__ == "__main__":
    main()
