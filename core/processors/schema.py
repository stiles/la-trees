"""Convert source records to the common format described in PLANNING.md."""

import re

import geopandas as gpd
import pandas as pd

COLUMNS = [
    "place",
    "source_id",
    "site_status",
    "species_raw",
    "common_name",
    "botanical_name",
    "dbh_in",
    "height_ft",
    "dbh_raw",
    "height_raw",
    "address",
    "source_date",
    "collected_date",
    "geometry",
]

# Checked in order against the species text. These values mean the record
# isn't a standing tree, or that the source doesn't say what it is.
SPECIES_STATUS = [
    ("stump", r"\bstump\b"),
    ("vacant", r"\bvacant\b|planting (?:site|space)|potential site|replanting site"),
    ("inactive", r"obsolete site|unsuitable site"),
    ("unknown", r"myla311 added"),
]


def clean_text(series):
    text = series.astype("string").str.replace(r"\s+", " ", regex=True).str.strip()
    return text.mask(text.str.lower().isin(["", "none", "null", "n/a"]))


def clean_number(series):
    """Return numbers above zero. Sources use zero for sites with no measurement."""
    numbers = pd.to_numeric(series, errors="coerce")
    return numbers.where(numbers > 0).astype("float64")


def join_text(frame, columns):
    parts = [
        clean_text(frame[c].astype("string").str.replace(r"\.0$", "", regex=True)) for c in columns
    ]
    joined = parts[0].fillna("")
    for part in parts[1:]:
        joined = joined + " " + part.fillna("")
    return clean_text(joined)


def site_status(species, source_status, status_map):
    """Use the source's own status, then let the species text override trees."""
    if source_status is None:
        status = pd.Series("tree", index=species.index, dtype="string")
        status = status.mask(species.isna(), "unknown")
    else:
        status = source_status.map(status_map or {}).astype("string").fillna("unknown")
    text = species.fillna("")
    decided = pd.Series(False, index=species.index)
    for value, pattern in SPECIES_STATUS:
        match = text.str.contains(pattern, flags=re.I, regex=True) & ~decided
        status = status.mask(match, value)
        decided |= match
    return status


def convert(download, place, source, collected_date):
    """Return a GeoDataFrame in the common format, in EPSG:4326."""
    fields = source["fields"]
    raw = gpd.GeoDataFrame.from_features(download.features, crs=download.crs)
    named = [c for value in fields.values() for c in (value if isinstance(value, list) else [value])]
    missing = sorted(set(named) - set(raw.columns))
    if missing:
        raise ValueError(f"{place}: source no longer has these fields: {', '.join(missing)}")

    empty = pd.Series(pd.NA, index=raw.index, dtype="string")
    out = pd.DataFrame(index=raw.index)
    out["place"] = place
    out["source_id"] = raw[fields["source_id"]].astype("string")
    out["species_raw"] = raw[fields["species_raw"]].astype("string")
    species = clean_text(raw[fields["species_raw"]])
    out["site_status"] = site_status(
        species, raw[fields["status"]] if "status" in fields else None, source.get("status")
    )
    is_tree = out["site_status"] == "tree"
    for name in ("common_name", "botanical_name"):
        text = clean_text(raw[fields[name]]).str.lower() if name in fields else empty
        out[name] = text.where(is_tree)
    for name, original in (("dbh_in", "dbh_raw"), ("height_ft", "height_raw")):
        has = name in fields
        out[name] = clean_number(raw[fields[name]]) if has else pd.Series(float("nan"), raw.index)
        text = clean_text(raw[fields[name]]) if has else empty
        numeric = pd.to_numeric(text, errors="coerce").notna()
        out[original] = text.mask(numeric)
    address = fields.get("address")
    if address:
        out["address"] = join_text(raw, address if isinstance(address, list) else [address])
    else:
        out["address"] = empty
    out["source_date"] = download.last_edited or None
    out["source_date"] = out["source_date"].astype("string")
    out["collected_date"] = collected_date
    return gpd.GeoDataFrame(out, geometry=raw.geometry, crs=raw.crs).to_crs(4326)[COLUMNS]
