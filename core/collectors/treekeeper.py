"""Download a TreeKeeper layer through its WFS service."""

from .base import Download, DownloadError, fetch_pages, get_json


def fetch_wfs(session, url, layer, crs, key, page_size=100000, timeout=120):
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeName": layer,
        "outputFormat": "application/json",
        "sortBy": f"{key} A",
    }

    def request(offset, count):
        page = {**params, "startIndex": offset, "count": count}
        return get_json(session, url, page, timeout)

    expected = request(0, 1).get("numberMatched")
    if not isinstance(expected, int) or expected == 0:
        raise DownloadError(f"{layer}: server reports {expected!r} records")
    features = fetch_pages(lambda offset: request(offset, page_size)["features"], expected, key)
    return Download(features=features, crs=crs)
