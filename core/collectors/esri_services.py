"""Download a layer from an ArcGIS feature service."""

from datetime import datetime, timezone

from .base import Download, DownloadError, fetch_pages, get_json


def describe(session, url, timeout=120):
    """Return the layer's ID field, page limit and last edit date and time."""
    info = get_json(session, url, {"f": "json"}, timeout)
    editing = info.get("editingInfo") or {}
    edited = editing.get("dataLastEditDate") or editing.get("lastEditDate")
    key = info.get("objectIdField") or next(
        (f["name"] for f in info.get("fields", []) if f["type"] == "esriFieldTypeOID"), None
    )
    if not key:
        raise DownloadError(f"{url}: no object ID field")
    return {
        "key": key,
        "page_size": info.get("maxRecordCount") or 1000,
        "edited_at": edited,
        "last_edited": (
            datetime.fromtimestamp(edited / 1000, tz=timezone.utc).date().isoformat() if edited else ""
        ),
    }


def fetch_esri(session, url, timeout=120, layer=None):
    layer = layer or describe(session, url, timeout)
    query = f"{url}/query"
    everything = {"where": "1=1"}
    expected = get_json(
        session, query, {**everything, "returnCountOnly": "true", "f": "json"}, timeout
    ).get("count")
    if not expected:
        raise DownloadError(f"{url}: server reports {expected!r} records")

    def get_page(offset):
        params = {
            **everything,
            "outFields": "*",
            "outSR": 4326,
            "f": "geojson",
            "orderByFields": layer["key"],
            "resultOffset": offset,
            "resultRecordCount": layer["page_size"],
        }
        return get_json(session, query, params, timeout).get("features", [])

    features = fetch_pages(get_page, expected, layer["key"])
    return Download(features, "EPSG:4326", layer["last_edited"], {"edited_at": layer["edited_at"]})
