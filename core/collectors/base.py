"""Shared download code for live tree services."""

import sys
from dataclasses import dataclass, field

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class DownloadError(Exception):
    """A download failed or is incomplete. Nothing from it should be used."""


@dataclass
class Download:
    """Every feature from a source, plus what the server says about itself."""

    features: list
    crs: str
    last_edited: str = ""  # YYYY-MM-DD, or blank if the source doesn't say
    details: dict = field(default_factory=dict)


def make_session(retries=4):
    """Return a session that retries dropped connections and server errors."""
    retry = Retry(
        total=retries,
        backoff_factor=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def get_json(session, url, params, timeout):
    """Fetch JSON. ArcGIS reports errors with a 200 status, so check the body."""
    try:
        response = session.get(url, params=params, timeout=timeout)
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        raise DownloadError(f"{url}: {error}") from error
    if "error" in data:
        raise DownloadError(f"{url}: {data['error']}")
    return data


def fetch_pages(get_page, expected, key):
    """Collect pages until the server's record count is reached.

    get_page(offset) returns a list of features. The offset moves ahead by the
    number of records received, because servers can return fewer than requested.
    """
    features = []
    while len(features) < expected:
        page = get_page(len(features))
        if not page:
            break
        features.extend(page)
        if sys.stdout.isatty():
            print(f"\r  {len(features):,} of {expected:,}", end="", flush=True)
    print(f"\r  downloaded {len(features):,} of {expected:,}", flush=True)
    if len(features) != expected:
        raise DownloadError(f"got {len(features):,} records, server reports {expected:,}")
    distinct = len({f["properties"].get(key) for f in features})
    if distinct != expected:
        raise DownloadError(f"{expected - distinct:,} repeated {key} values across pages")
    return features
