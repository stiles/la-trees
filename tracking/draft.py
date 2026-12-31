"""Write records request letters and log them as drafts.

Reads registry/places.csv, writes one letter per place to
tracking/letters/<round>/ and adds a draft row to tracking/requests.csv.
Places that already have a row for the round are skipped. Nothing is sent.

A place can have its own letter in tracking/templates/<slug>.txt. The rest use
request.txt.

Usage:
    python -m tracking.draft --round 2027 --group 3
    python -m tracking.draft --round 2027 --slug pasadena
"""

import argparse
import csv
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent.parent
PLACES = ROOT / "registry" / "places.csv"
REQUESTS = ROOT / "tracking" / "requests.csv"
TEMPLATES = ROOT / "tracking" / "templates"
LETTERS = ROOT / "tracking" / "letters"


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--round", required=True, help="label for the round, such as 2027")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--group", help="draft letters for every place in a group")
    target.add_argument("--slug", nargs="+", help="draft letters for specific places")
    args = parser.parse_args()

    _, places = read_csv(PLACES)
    if args.slug:
        unknown = set(args.slug) - {p["slug"] for p in places}
        if unknown:
            parser.error(f"not in {PLACES.name}: {', '.join(sorted(unknown))}")
        selected = [p for p in places if p["slug"] in args.slug]
    else:
        selected = [p for p in places if p["group"] == args.group]
        if not selected:
            parser.error(f"no places in group {args.group}")

    fields, requests = read_csv(REQUESTS)
    logged = {(r["slug"], r["round"]) for r in requests}
    folder = LETTERS / args.round
    folder.mkdir(parents=True, exist_ok=True)

    added = []
    for place in selected:
        if (place["slug"], args.round) in logged:
            print(f"skipped {place['slug']}: already logged for {args.round}")
            continue
        own = TEMPLATES / f"{place['slug']}.txt"
        path = own if own.exists() else TEMPLATES / "request.txt"
        template = Template(path.read_text(encoding="utf-8"))
        letter = template.substitute(name=f"the City of {place['name']}")
        (folder / f"{place['slug']}.txt").write_text(letter, encoding="utf-8")
        row = dict.fromkeys(fields, "")
        row.update(
            slug=place["slug"],
            round=args.round,
            sent_via=place["request_via"],
            contact=place["request_contact"],
            status="draft",
        )
        added.append(row)
        print(f"drafted {place['slug']}: {place['request_contact'] or 'no contact yet'}")

    if added:
        with open(REQUESTS, "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=fields, lineterminator="\n").writerows(added)
    print(f"{len(added)} letters in {folder.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
