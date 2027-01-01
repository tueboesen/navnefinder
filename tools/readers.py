# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""How many people read each article on a Wikipedia in a typical month, from Wikimedia's monthly files (CC0):
https://dumps.wikimedia.org/other/pageview_complete/

Asking about one article at a time takes more requests than they allow. Each file is 4 GB, for all wikis in the order of
their names, so we only fetch the part of ours. It is packed as bzip2, whose blocks can be unpacked one by one. They begin at any
bit, with a fixed number of 48 bits that is looked for."""
import bz2
import concurrent.futures
import json
import statistics
import time
import urllib.request

from fetch import AGENT

MONTHS = [f"{year}-{month:02}" for year in range(2022, 2027) for month in (2, 5, 8, 11)]  # move them along
FILE = "https://dumps.wikimedia.org/other/pageview_complete/monthly/{}/{}/pageviews-{}-user.bz2"
BLOCK = 0x314159265359.to_bytes(6, "big")
PROBE = 2_200_000  # enough to hold a whole block wherever it starts
NEAR, PIECE = 8_000_000, 24_000_000  # when to stop looking for the beginning, and how much to fetch at a time


def get(url, first=None, last=None):
    """Bytes first to last of it, or its length."""
    headers = {"User-Agent": AGENT} | ({} if first is None else {"Range": f"bytes={first}-{last}"})
    request = urllib.request.Request(url, headers=headers, method="HEAD" if first is None else "GET")
    for wait in (10, 60, None):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return int(response.headers["Content-Length"]) if first is None else response.read()
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)


def unpack(data):
    """The text in a piece of a bzip2 file, from the first whole block to the last. Each block has a checksum."""
    number, starts = int.from_bytes(data, "big"), []
    for shift in range(8):
        moved = (number << shift).to_bytes(len(data) + 1, "big")
        at = moved.find(BLOCK)
        if at >= 0:
            starts.append((at * 8 - shift, moved, at))
    _, moved, at = min(starts)
    unpacker = bz2.BZ2Decompressor()
    text = unpacker.decompress(b"BZh9" + moved[at:])
    if unpacker.eof:
        raise ValueError("the file is packed in another way than it used to be")
    return text


def month_of(wiki, month, cache):
    """{title: [the page's number, readers]} on the wiki that month."""
    cached = cache / f"readers-{wiki}-{month}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    url, wanted = FILE.format(month[:4], month, month.replace("-", "")), wiki.encode() + b" "

    def first_line(at):
        return unpack(get(url, at, at + PROBE)).split(b"\n", 2)[1]

    size = get(url)
    low, high = 0, size  # the wiki begins after low; high is after its beginning
    while high - low > NEAR:
        middle = (low + high) // 2
        low, high = (middle, high) if first_line(middle) < wanted else (low, middle)
    found, at = {}, low
    while True:  # pieces that overlap, so that the block cut in two at the end of one is whole in the next
        lines = unpack(get(url, at, min(at + PIECE + PROBE, size - 1))).split(b"\n")
        for line in lines[1:-1]:
            if line.startswith(wanted):
                _, title, page, access, count, hours = line.split(b" ")
                found.setdefault(title, {})[access, page] = int(count)  # some are also there without a number
        if lines[-2] > wanted and not lines[-2].startswith(wanted):
            break
        at += PIECE
    pages = {title.decode("utf-8", "replace").replace("_", " "): [
        next((page.decode() for _, page in ways if page != b"null"), ""), sum(ways.values())]
        for title, ways in found.items()}
    if len(pages) < 10000:
        raise ValueError(f"only {len(pages)} pages on {wiki} in {month}")
    cached.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    print(f"readers of {wiki} {month}: {len(pages)} pages", flush=True)
    return pages


def readers(wiki, titles, cache):
    """{title: readers in a typical month}. The typical month, not the average, so that a death or a scandal doesn't
    decide. An article keeps its number when it is renamed, so months under an old title count as well."""
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        months = list(pool.map(lambda month: month_of(wiki, month, cache), MONTHS))
    number = {title: page for pages in months for title, (page, _) in pages.items() if page}
    by_number = []
    for pages in months:
        counts = {}
        for title, (page, count) in pages.items():
            counts[page or title] = counts.get(page or title, 0) + count
        by_number.append(counts)
    return {title: statistics.median(counts.get(number.get(title, title), 0) for counts in by_number) for title in titles}
