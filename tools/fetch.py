# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""One HTTP helper for the data builders: reuses connections and asks for compressed answers."""
import gzip
import http.client
import threading
import urllib.parse

AGENT = "navnefinder-data-builder/1.0 (open source baby name app)"
_local = threading.local()


class HttpError(Exception):
    def __init__(self, status, url, wait=""):
        super().__init__(f"HTTP {status} from {url}")
        self.status = status
        self.wait = int(wait) if (wait or "").isdigit() else 0  # seconds, when the server says


def fetch(url, data=None):
    """GET, or POST with data. Connection trouble raises OSError or http.client.HTTPException."""
    parts = urllib.parse.urlsplit(url)
    pool = _local.__dict__.setdefault("pool", {})
    fresh = parts.netloc not in pool
    if fresh:
        pool[parts.netloc] = http.client.HTTPSConnection(parts.netloc, timeout=60)
    connection = pool[parts.netloc]
    headers = {"User-Agent": AGENT, "Accept-Encoding": "gzip"}
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        connection.request("GET" if data is None else "POST",
                           parts.path + ("?" + parts.query if parts.query else ""), body, headers)
        response = connection.getresponse()
        raw = response.read()
    except (OSError, http.client.HTTPException):
        connection.close()
        del pool[parts.netloc]
        if fresh:
            raise
        return fetch(url, data)  # the server had closed the idle connection: once more, anew
    if response.status >= 300:
        raise HttpError(response.status, url, response.getheader("Retry-After"))
    if response.getheader("Content-Encoding") == "gzip":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8")
