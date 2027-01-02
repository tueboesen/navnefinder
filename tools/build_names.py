#!/usr/bin/env python3
# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""Build the data files from the two official Danish sources.

  data/names.tsv    name, gender (M/F/U)                     Familieretshuset, approved first names
  data/births.tsv   name, sex (M/F), births per year         Danmarks Statistik, newborns since 1985
  data/living.tsv   name, men, women, per year            Danmarks Statistik, everyone living in Denmark with it
  data/updated.txt  the day names.tsv was last the same as the official list

Danmarks Statistik has no bulk file, only a lookup of one name at a time, so this takes a few
hours. Three lookups run at a time to go easy on their server; please don't raise that. Answers are
kept in tools/cache/, so an interrupted run continues where it stopped. Delete the cache to start
over, which is worth doing once a year after the July release.

Numbers below 3 are never published: a 0 in births.tsv means 0, 1 or 2. Names without a row had fewer than 3
every year. In living.tsv a 1 means 1 or 2.

With --living it only looks up living.tsv, which is new every February and takes about half an hour.

With --check it only compares names.tsv with the official list, which takes a few seconds: when they
are the same, updated.txt gets today's date, otherwise it tells what is different.
"""
import concurrent.futures
import html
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
LIVING = "https://www.dst.dk/da/DstDk-Global/Webredaktion/Navne/HostHvorMangeHedder?ajax=1"
WORKERS = 3
DIFFERENT = 3  # what --check ends with when the lists differ, for .github/workflows/names.yml
ROOT = pathlib.Path(__file__).resolve().parent.parent
UPDATED = ROOT / "data" / "updated.txt"
CACHE = ROOT / "tools" / "cache" / "births.jsonl"


def patiently(url, data):
    for wait in (5, 30, 120, None):
        try:
            return fetch(url, data)
        except HttpError as e:
            if e.status in (401, 403, 429) or wait is None:
                raise  # told to stop: stop
        except (OSError, http.client.HTTPException):
            if wait is None:
                raise
        time.sleep(wait)


def living(name):
    """(year, men, women) with the name as a first name on 1 January. 1 stands for 1 or 2: they only
    say that it is fewer than 3."""
    text = html.unescape(patiently(LIVING, {"firstName": name, "lastName": "", "lang": "da",
                                            "id": "{1312E947-E0D1-4859-9112-ED90EEB4BBDC}"}))
    year = int(re.search(r'<th colspan="2">\s*(\d{4})\s*</th>', text).group(1))
    found = {"Mænd": 0, "Kvinder": 0}
    few = {"mænd": "Mænd", "kvinder": "Kvinder"}
    for what, count in re.findall(r"<tr><td>(.*?)</td><td[^>]*>(.*?)</td></tr>", text, re.S):
        who = what.split()[0]
        if who in found and re.fullmatch(r"[\d.]+", count):
            found[who] = int(count.replace(".", ""))
        elif (m := re.match(r"Der er færre end 3 (\w+) med", what)) and m[1] in few:
            found[few[m[1]]] = 1
        elif not what.startswith("Der er ingen"):
            raise ValueError(f"{name}: {what!r} {count!r}")
    return year, found["Mænd"], found["Kvinder"]


def write_living():
    names = [line.split("\t")[0] for line in
             (ROOT / "data" / "names.tsv").read_text(encoding="utf-8").splitlines()]
    CACHE.parent.mkdir(exist_ok=True)
    cache = CACHE.with_name("living.jsonl")
    known = dict(map(json.loads, cache.read_text(encoding="utf-8").splitlines())) if cache.exists() else {}
    todo = [n for n in names if n not in known]
    with cache.open("a", encoding="utf-8") as file, concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        for done, (name, found) in enumerate(zip(todo, pool.map(living, todo)), 1):
            known[name] = found
            file.write(json.dumps([name, found], ensure_ascii=False) + "\n")
            if done % 5000 == 0:
                print(f"{done} of {len(todo)}", flush=True)
    years = {known[n][0] for n in names}
    if len(years) != 1:
        raise SystemExit(f"from several years {years} (stale cache?): nothing written")
    # They only tell this year's numbers, so those from the years before are kept beside them.
    path, year, before, old = ROOT / "data" / "living.tsv", years.pop(), [], {}
    if path.exists():
        head, *lines = path.read_text(encoding="utf-8").splitlines()
        all_years = [int(y) for y in re.findall(r"\d{4}", head)]
        before = [y for y in all_years if y < year]
        for line in lines:
            name, *sexes = line.split("\t")
            old[name] = [x.split(",")[:len(before)] for x in sexes]
    none = [["0"] * len(before)] * 2
    rows = [(n, *(",".join([*had, str(now)]) for had, now in zip(old.get(n, none), known[n][1:]))) for n in names
            if any(known[n][1:]) or n in old]
    path.write_text(f"# living in Denmark on 1 January {' '.join(map(str, [*before, year]))}: men, women\n"
                    + "".join("\t".join(row) + "\n" for row in rows), encoding="utf-8")
    print(f"wrote {len(rows)} names with {sum(sum(known[n][1:]) for n in names)} people")


def lookup(name):
    """{"M": [births per year], "F": [...]}, empty when the name never reached 3."""
    text = patiently(LOOKUP, {"name": name})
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
        print(f"{title}: {len(names)} {', '.join(sorted(names)[:200])}")
    print("run this again without --check to fetch the new list")
    raise SystemExit(DIFFERENT)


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
    (ROOT / "data" / "names.tsv").write_text(
        "".join(f"{n}\t{genders[n]}\n" for n in sorted(genders)), encoding="utf-8")
    UPDATED.write_text(today)
    (ROOT / "data" / "births.tsv").write_text(
        f"# births per year {years[0]}-{years[-1]}; 0 means fewer than 3\n"
        + "".join(f"{n}\t{sex}\t{','.join(map(str, b))}\n" for n, sex, b in rows),
        encoding="utf-8")
    print(f"wrote {len(genders)} names; {len({r[0] for r in rows})} with births, "
          f"{years[0]}-{years[-1]}")
    write_living()


if __name__ == "__main__":
    check() if "--check" in sys.argv[1:] else write_living() if "--living" in sys.argv[1:] else main()
