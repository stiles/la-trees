import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point, box

from core.collectors.base import Download, DownloadError, fetch_pages
from core.jacarandas import drop_repeats, is_jacaranda
from core.processors import compare, convert, find_problems, summarize

SETTINGS = {
    "min_share_inside": 0.99,
    "boundary_buffer_feet": 200,
    "max_tree_change": 0.10,
    "max_species_drop": 5,
}
BOUNDARY = gpd.GeoDataFrame(geometry=[box(-118.5, 33.9, -118.1, 34.3)], crs=4326)
SOURCE = {
    "fields": {
        "source_id": "id",
        "species_raw": "species",
        "common_name": "species",
        "dbh_in": "dbh",
        "address": ["number", "street"],
    }
}


def feature(i, species="Jacaranda", lon=-118.3, lat=34.1, **extra):
    properties = {"id": i, "species": species, "dbh": 12, "number": 100.0, "street": "MAIN ST", **extra}
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": properties,
    }


def trees(features):
    return convert(Download(features, "EPSG:4326"), "test", SOURCE, "2027-01-01")


def test_pages_smaller_than_requested_are_not_skipped():
    records = [feature(i) for i in range(2500)]
    # The server returns 1,000 at a time no matter what is asked for
    got = fetch_pages(lambda offset: records[offset : offset + 1000], 2500, "id")
    assert [f["properties"]["id"] for f in got] == list(range(2500))


def test_short_download_is_an_error():
    records = [feature(i) for i in range(900)]
    with pytest.raises(DownloadError, match="got 900"):
        fetch_pages(lambda offset: records[offset : offset + 500], 1000, "id")


def test_repeated_records_across_pages_are_an_error():
    records = [feature(i) for i in range(500)]
    with pytest.raises(DownloadError, match="repeated"):
        fetch_pages(lambda offset: records, 1000, "id")


@pytest.mark.parametrize(
    "species, status",
    [
        ("jacaranda", "tree"),
        ("unknown species", "tree"),
        ("Vacant Site (UFD)", "vacant"),
        ("Potential Site CD14", "vacant"),
        ("Stump - Do Not Grind", "stump"),
        ("Obsolete site", "inactive"),
        ("MyLA311 Added", "unknown"),
        ("", "unknown"),
        (None, "unknown"),
    ],
)
def test_site_status(species, status):
    assert trees([feature(1, species)])["site_status"].tolist() == [status]


def test_source_status_is_used_and_species_can_override_it():
    source = {
        "fields": {**SOURCE["fields"], "status": "state"},
        "status": {"Active": "tree", "Vacant": "vacant"},
    }
    records = [
        feature(1, state="Active"),
        feature(2, state="Vacant"),
        feature(3, "STUMP", state="Active"),
        feature(4, None, state="Active"),
        feature(5, state="New value"),
    ]
    out = convert(Download(records, "EPSG:4326"), "test", source, "2027-01-01")
    assert out["site_status"].tolist() == ["tree", "vacant", "stump", "tree", "unknown"]


def test_values_are_cleaned():
    out = trees([feature(1, " Chinese  Elm "), feature(2, dbh=0), feature(3, dbh="7-12")])
    assert out["common_name"][0] == "chinese elm"
    assert out["species_raw"][0] == " Chinese  Elm "
    assert out["address"][0] == "100 MAIN ST"
    assert out["dbh_in"].isna().tolist() == [False, True, True]
    assert out["dbh_raw"][2] == "7-12"


def test_missing_source_field_is_an_error():
    record = feature(1)
    del record["properties"]["dbh"]
    with pytest.raises(ValueError, match="dbh"):
        trees([record])


def problems(new, last=None):
    return find_problems(new, summarize(new), last or {}, BOUNDARY, SETTINGS)


def test_checks():
    good = trees([feature(i) for i in range(100)])
    assert problems(good) == []
    assert problems(good, {"trees": 95}) == []
    assert "changed" in problems(good, {"trees": 200})[0]
    kansas = trees([feature(i, lon=-96.0, lat=40.0) for i in range(100)])
    assert "inside" in problems(kansas)[0]
    unnamed = good.assign(common_name=None)
    assert "species" in problems(unnamed, {"trees": 100, "species_share": 100})[0]


def test_compare():
    old = trees([feature(1), feature(2), feature(3), feature(4)])
    new = trees([feature(1), feature(2, "Stump"), feature(3, lon=-118.31), feature(5)])
    assert compare(new, old) == {
        "added": 1,
        "removed": 1,
        "changed": 1,
        "moved_over_10_feet": 1,
        "tree_to_vacant_or_stump": 1,
        "vacant_or_stump_to_tree": 0,
    }


def test_jacarandas_are_matched_by_name_or_code():
    values = pd.Series(["Jacaranda mimosifolia", "JACARANDA ", "jami", "Ficus benjamina", "", None])
    assert is_jacaranda(values).tolist() == [True, True, True, False, False, False]


def test_repeated_locations_are_dropped():
    points = [Point(-118.3, 34.1), Point(-118.3000001, 34.1), Point(-118.31, 34.1)]
    assert len(drop_repeats(gpd.GeoDataFrame(geometry=points, crs=4326))) == 2
