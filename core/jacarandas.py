"""Build the countywide jacaranda file used by the map.

Uses data/current/<slug>.parquet for places that core.update collects and the
files in data/municipalities/ for the rest. Trees in the city files that fall
outside the city are dropped, since some files have thousands of points with the
wrong coordinates. Places in data/current/ were already checked, and LA County
looks after some trees inside cities, so those are kept. Nothing is uploaded.

Usage:
    python -m core.jacarandas
    python tools/build_map_data.py data/processed/lacounty_jacaranda_locations.geojson
"""

import csv
from pathlib import Path

import geopandas as gpd
import pandas as pd

from .update import BOUNDARIES, CURRENT, PLACES, ROOT, load_yaml

MUNICIPALITIES = ROOT / "data" / "municipalities"
OUT = ROOT / "data" / "processed" / "lacounty_jacaranda_locations.geojson"
AREAS = "https://stilesdata.com/la/la_city_hoods_county_munis.geojson"
FEET = "EPSG:2229"

# Files that don't follow <slug>/<slug>.geojson
FILES = {
    "burbank": ["burbank/burbank-all.geojson"],
    "santa-clarita": [
        "santa-clarita/santa-clarita.geojson",
        "santa-clarita-parks/santa-clarita-parks.geojson",
    ],
}

# Species fields in the city files, in lower case
SPECIES_FIELDS = {
    "species", "botanical", "botanical_", "botanicaln", "botanicalna", "botani8d",
    "botname", "btncl_n", "spp", "com_name", "common_name", "commonname", "cmmn_nm",
}  # fmt: skip

TYPES = {
    "standalone-city": "standalone city",
    "segment-of-a-city": "neighborhood in Los Angeles",
    "unincorporated-area": "unincorporated place in Los Angeles County",
}


def is_jacaranda(values):
    """Match the name, or JAMI, the code some cities use for Jacaranda mimosifolia."""
    text = values.fillna("").astype(str).str.strip().str.lower()
    return text.str.contains("jacaranda") | (text == "jami")


def read_city_file(path):
    trees = gpd.read_file(path)
    fields = [c for c in trees.columns if c.lower() in SPECIES_FIELDS]
    if not fields:
        raise ValueError(f"no species field in {path}")
    match = pd.concat([is_jacaranda(trees[c]) for c in fields], axis=1).any(axis=1)
    return trees.loc[match, ["geometry"]].to_crs(FEET)


def read_place(slug):
    """Return a place's jacarandas and where they came from, or None without a file."""
    current = CURRENT / f"{slug}.parquet"
    if current.exists():
        trees = gpd.read_parquet(current)
        match = (trees["site_status"] == "tree") & is_jacaranda(trees["species_raw"])
        return trees.loc[match, ["geometry"]].to_crs(FEET), "current"
    paths = [MUNICIPALITIES / f for f in FILES.get(slug, [f"{slug}/{slug}.geojson"])]
    if not all(p.exists() for p in paths):
        return None
    return pd.concat([read_city_file(p) for p in paths], ignore_index=True), "city file"


def drop_repeats(trees):
    """Keep one tree at each location, rounded to about 4 inches."""
    points = trees.to_crs("EPSG:4326")
    points["geometry"] = gpd.points_from_xy(points.geometry.x.round(6), points.geometry.y.round(6))
    return points[~points.geometry.to_wkb().duplicated()]


def load_areas():
    areas = gpd.read_file(AREAS).to_crs("EPSG:4326")
    areas["type_desc"] = areas["type"].map(TYPES)
    areas["region_desc"] = areas["region"].str.replace("-", " ").str.title().str.replace(" La", "")
    return areas[["name", "type_desc", "region_desc", "geometry"]]


def main():
    buffer_feet = load_yaml("settings.yaml")["checks"]["boundary_buffer_feet"]
    boundaries = gpd.read_file(BOUNDARIES).to_crs(FEET).set_index("slug").geometry
    with open(PLACES, newline="", encoding="utf-8") as f:
        slugs = [row["slug"] for row in csv.DictReader(f)]

    frames = []
    print(f"{'place':28}{'records':>9}{'kept':>9}  source")
    for slug in slugs:
        found = read_place(slug)
        if found is None:
            continue
        trees, source = found
        kept = trees
        if source == "city file":
            kept = trees[trees.within(boundaries[slug].buffer(buffer_feet))]
        kept = drop_repeats(kept)
        print(f"{slug:28}{len(trees):>9,}{len(kept):>9,}  {source}")
        frames.append(kept)

    trees = drop_repeats(pd.concat(frames, ignore_index=True))
    joined = trees.sjoin(load_areas(), predicate="within")
    joined = joined[~joined.index.duplicated()].drop(columns="index_right")
    joined["jacaranda_count"] = joined.groupby("name")["name"].transform("size")
    columns = ["name", "type_desc", "region_desc", "jacaranda_count", "geometry"]
    joined = joined[columns].fillna({"region_desc": ""})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    joined.to_file(OUT, driver="GeoJSON", COORDINATE_PRECISION=6)
    print(f"{len(joined):,} jacarandas in {joined['name'].nunique()} areas")
    print(f"saved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
