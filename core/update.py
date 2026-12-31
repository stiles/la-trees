"""Download live sources, convert them and check them against the last version.

A new file replaces data/current/<slug>.parquet only if every check passes.
Otherwise it's saved as data/current/<slug>.held.parquet and the last version
stays in place. Nothing is uploaded. See core.publish for that.

Usage:
    python -m core.update los-angeles unincorporated-la-county
    python -m core.update --due
    python -m core.update unincorporated-la-county --accept

Options:
    --due      update every live source whose next_due date has passed
    --force    download even if the source's edit date hasn't changed
    --accept   replace the last version even if checks fail, after a manual look
"""

import argparse
import csv
import gzip
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import geopandas as gpd
import yaml

from .collectors import DownloadError, describe, fetch_esri, fetch_wfs, make_session
from .processors import compare, convert, find_problems, summarize

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "core" / "config"
PLACES = ROOT / "registry" / "places.csv"
BOUNDARIES = ROOT / "data" / "reference" / "place_boundaries.geojson"
CURRENT = ROOT / "data" / "current"
RAW = ROOT / "data" / "raw"
DAYS_BETWEEN_CHECKS = {"1": 7, "2": 30}


def load_yaml(name):
    return yaml.safe_load((CONFIG / name).read_text(encoding="utf-8"))


def read_places():
    with open(PLACES, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def write_places(fields, places):
    temporary = PLACES.with_suffix(".tmp")
    with open(temporary, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(places)
    os.replace(temporary, PLACES)


def save_raw(download, slug, today):
    """Keep the records as received, compressed."""
    folder = RAW / slug
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{today}.geojson.gz"
    temporary = path.with_suffix(".tmp")
    with gzip.open(temporary, "wt", encoding="utf-8", compresslevel=5) as f:
        json.dump({"type": "FeatureCollection", "crs_name": download.crs, "features": download.features}, f)
    os.replace(temporary, path)
    return path


def save_parquet(trees, path):
    temporary = path.with_suffix(".tmp")
    trees.to_parquet(temporary, index=False, compression="zstd")
    os.replace(temporary, path)


def update(place, source, settings, today, force=False, accept=False):
    """Update one place. Returns "updated", "unchanged" or "held"."""
    slug = place["slug"]
    print(f"\n{place['name']}")
    CURRENT.mkdir(parents=True, exist_ok=True)
    current = CURRENT / f"{slug}.parquet"
    held = CURRENT / f"{slug}.held.parquet"
    report_path = CURRENT / f"{slug}.json"
    last = json.loads(report_path.read_text()) if report_path.exists() else {}

    session = make_session(settings["download"]["retries"])
    timeout = settings["download"]["timeout"]
    url = place["source_url"]
    if source["type"] == "esri":
        layer = describe(session, url, timeout)
        same = layer["edited_at"] and layer["edited_at"] == last.get("edited_at")
        if same and current.exists() and not force:
            print(f"  no edits since {layer['last_edited']}")
            place["checked_date"] = today
            return "unchanged"
        download = fetch_esri(session, url, timeout, layer)
    elif source["type"] == "wfs":
        download = fetch_wfs(
            session, url, source["layer"], source["crs"], source["fields"]["source_id"],
            settings["download"]["wfs_page_size"], timeout,
        )
    else:
        raise ValueError(f"{slug}: unknown source type {source['type']}")

    save_raw(download, slug, today)
    trees = convert(download, slug, source, today)
    summary = summarize(trees)
    boundaries = gpd.read_file(BOUNDARIES)
    boundary = boundaries[boundaries["slug"] == source.get("boundary", slug)]
    if boundary.empty:
        raise ValueError(f"{slug}: no boundary in {BOUNDARIES.name}")

    old = gpd.read_parquet(current) if current.exists() else None
    baseline = last or {"trees": int(place["tree_count"] or 0)}
    problems = find_problems(trees, summary, baseline, boundary, settings["checks"])
    report = {
        "place": slug,
        "collected_date": today,
        "source_date": download.last_edited,
        **download.details,
        **summary,
        "compared_with": last.get("collected_date", ""),
        "changes": compare(trees, old) if old is not None else {},
    }
    for name in ("sites", "trees", "status", "species_share", "share_inside", "repeated_points", "changes"):
        print(f"  {name}: {report[name]}")

    place["checked_date"] = today
    if problems and not accept:
        save_parquet(trees, held)
        print("  HELD, last version kept:")
        for problem in problems:
            print(f"    - {problem}")
        return "held"

    save_parquet(trees, current)
    held.unlink(missing_ok=True)
    report["accepted_problems"] = problems
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    place.update(
        source_date=download.last_edited or place["source_date"],
        collected_date=today,
        site_count=summary["sites"],
        tree_count=summary["trees"],
        next_due=(date.fromisoformat(today) + timedelta(DAYS_BETWEEN_CHECKS[place["group"]])).isoformat(),
    )
    print(f"  saved {current.relative_to(ROOT)}")
    return "updated"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("slugs", nargs="*")
    parser.add_argument("--due", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--accept", action="store_true")
    args = parser.parse_args()

    today = date.today().isoformat()
    sources, settings = load_yaml("sources.yaml"), load_yaml("settings.yaml")
    fields, places = read_places()
    by_slug = {p["slug"]: p for p in places}
    slugs = args.slugs
    if args.due:
        slugs = [s for s in sources if by_slug[s]["next_due"] <= today]
        if not slugs:
            print("Nothing is due")
            return
    unknown = [s for s in slugs if s not in sources or s not in by_slug]
    if unknown or not slugs:
        parser.error(f"choose from: {', '.join(sources)}")

    results = {}
    for slug in slugs:
        try:
            results[slug] = update(by_slug[slug], sources[slug], settings, today, args.force, args.accept)
        except (DownloadError, ValueError) as error:
            print(f"  FAILED, last version kept: {error}")
            results[slug] = "failed"
        write_places(fields, places)

    print("\n" + ", ".join(f"{slug}: {result}" for slug, result in results.items()))
    if {"held", "failed"} & set(results.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
