#!/usr/bin/env python3
# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""Build the data files from the two official Danish sources.

  data/names.tsv    name, gender (M/F/U)                     Familieretshuset, approved first names
  data/births.tsv   name, sex (M/F), births per year         Danmarks Statistik, newborns since 1985
  data/updated.txt  the day names.tsv was last the same as the official list
  data/removed.tsv  names that were on an earlier list, so answers to them can still come in

Danmarks Statistik has no bulk file, only a lookup of one name at a time, so this takes a few
hours. Three lookups run at a time to go easy on their server; please don't raise that. Answers are
kept in tools/cache/, so an interrupted run continues where it stopped. Delete the cache to start
over, which is worth doing once a year after the July release.

Numbers below 3 are never published: a 0 means 0, 1 or 2. Names without a row had fewer than 3 every
year.

With --check it only compares names.tsv with the official list, which takes a few seconds: when they
are the same, updated.txt gets today's date, otherwise it tells what is different.
"""
import concurrent.futures
import http.client
import json
import pathlib
import re
import sys
import time

from fetch import HttpError, fetch

NAMES = ("https://navneapi.familieretshuset.dk/api/Names?MinLength=1&MaxLength=25"
         "&IsMale=true&IsFemale=true&IsUnisex=true"
         "&Pagination.PageNumber=1&Pagination.PageSize=120000")
PAGE = "https://www.dst.dk/da/Statistik/emner/borgere/navne/navne-til-nyfoedte"
LOOKUP = "https://www.dst.dk/da/DstDk-Global/Webredaktion/Navne/HostNavneBarometer?ajax=1"
WORKERS = 3
ROOT = pathlib.Path(__file__).resolve().parent.parent
UPDATED = ROOT / "data" / "updated.txt"
CACHE = ROOT / "tools" / "cache" / "births.jsonl"


def lookup(name):
    """{"M": [births per year], "F": [...]}, empty when the name never reached 3."""
    for wait in (5, 30, 120, None):
        try:
            text = fetch(LOOKUP, {"name": name})
            break
        except HttpError as e:
            if e.status in (401, 403, 429) or wait is None:
                raise  # told to stop: stop
        except (OSError, http.client.HTTPException):
            if wait is None:
                raise
        time.sleep(wait)
    found = {}
    for key, births in (json.loads(text) if text.strip() else {}).items():
        spelled, sex = re.fullmatch(r"(.+) \(([MK])\)", key).groups()
        if spelled != name.upper():
            raise ValueError(f"asked for {name}, got {key}")
        found["F" if sex == "K" else "M"] = births
    return found


def official():
    items = json.loads(fetch(NAMES))["items"]
    genders = {" ".join(i["name"].split()): i["gender"][0] for i in items}
    if len(genders) < 50000 or set(genders.values()) != set("MFU"):
        raise SystemExit(f"unexpected name list ({len(genders)} names): nothing written")
    return genders


def check():
    genders = official()
    ours = dict(line.split("\t") for line in
                (ROOT / "data" / "names.tsv").read_text(encoding="utf-8").splitlines())
    if ours == genders:
        UPDATED.write_text(time.strftime("%Y-%m-%d\n"))
        print(f"the same {len(ours)} names; updated.txt has today's date")
        return
    for title, names in (("new", genders.keys() - ours.keys()), ("gone", ours.keys() - genders.keys()),
                         ("other gender", {n for n in genders if ours.get(n, genders[n]) != genders[n]})):
        print(f"{title}: {len(names)} {', '.join(sorted(names)[:20])}")
    raise SystemExit("run this again without --check to fetch the new list")


def main():
    genders, today = official(), time.strftime("%Y-%m-%d\n")
    years = json.loads(re.search(r"var years = (\[[^]]+\])", fetch(PAGE)).group(1))

    CACHE.parent.mkdir(exist_ok=True)
    births = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding="utf-8").splitlines():
            name, found = json.loads(line)
            births[name] = found
    todo = [n for n in sorted(genders) if n not in births]
    print(f"{len(genders)} names, {len(todo)} left to look up", flush=True)
    with CACHE.open("a", encoding="utf-8") as cache, \
            concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        try:
            for done, (name, found) in enumerate(zip(todo, pool.map(lookup, todo)), 1):
                births[name] = found
                cache.write(json.dumps([name, found], ensure_ascii=False) + "\n")
                if done % 1000 == 0:
                    cache.flush()
                    print(f"{done} of {len(todo)}", flush=True)
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            raise

    rows = [(n, sex, b) for n in sorted(genders) for sex, b in sorted(births[n].items())]
    if any(len(b) != len(years) for _, _, b in rows):
        raise SystemExit("a series doesn't cover every year (stale cache?): nothing written")
    listed, removed = ROOT / "data" / "names.tsv", ROOT / "data" / "removed.tsv"
    earlier = {line.split("\t")[0] for file in (listed, removed) if file.exists()
               for line in file.read_text(encoding="utf-8").splitlines()}
    removed.write_text("".join(f"{n}\n" for n in sorted(earlier - set(genders))), encoding="utf-8")
    listed.write_text(
        "".join(f"{n}\t{genders[n]}\n" for n in sorted(genders)), encoding="utf-8")
    UPDATED.write_text(today)
    (ROOT / "data" / "births.tsv").write_text(
        f"# births per year {years[0]}-{years[-1]}; 0 means fewer than 3\n"
        + "".join(f"{n}\t{sex}\t{','.join(map(str, b))}\n" for n, sex, b in rows),
        encoding="utf-8")
    print(f"wrote {len(genders)} names; {len({r[0] for r in rows})} with births, "
          f"{years[0]}-{years[-1]}")


if __name__ == "__main__":
    check() if "--check" in sys.argv[1:] else main()
