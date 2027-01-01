#!/usr/bin/env python3
# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the numbers and the people in data/ make sense, against figures we didn't build them from. Takes a few
seconds and changes nothing. Run it after every rebuild.

- All babies born in Denmark each year: ours are the names given to 3 or more, so a little fewer, never more.
- Everybody living in Denmark.
- Nobody can be younger than the babies: a name can't have been given to many more than have it today.
- People everybody in Denmark would expect to find under their name (EXPECTED).
"""
import json
import pathlib
import re
import sys
import urllib.parse

from fetch import fetch

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
EXPECTED = """Svend Tveskæg, Svend Auken, Niels Bohr, Niels Hausgaard, H.C. Ørsted, H.C. Andersen, N.F.S. Grundtvig, Karen Blixen, Søren Kierkegaard,
Margrete 1., Margrethe 2., Frederik 10., Mary, Christian 4., Gorm den Gamle, Harald Blåtand, Knud den Store, Valdemar Sejr,
Tove Ditlevsen, Inger Støjberg, Helle Thorning-Schmidt, Mette Frederiksen, Lars Løkke Rasmussen, Anders Fogh Rasmussen,
Poul Schlüter, Poul Nyrup Rasmussen, Pia Kjærsgaard, Michael Laudrup, Brian Laudrup, Peter Schmeichel, Kasper Schmeichel,
Christian Eriksen, Caroline Wozniacki, Viktor Axelsen, Jonas Vingegaard, Bjarne Riis, Mads Mikkelsen, Nikolaj Coster-Waldau,
Nikolaj Lie Kaas, Lars von Trier, Susanne Bier, Thomas Vinterberg, Sidse Babett Knudsen, Trine Dyrholm, Ghita Nørby,
Dirch Passer, Ove Sprogøe, Kim Larsen, Anne Linnet, Carl Nielsen, Bertel Thorvaldsen, Tycho Brahe, Ole Rømer, Inge Lehmann,
Ludvig Holberg, Benny Andersen, Klaus Rifbjerg, Dan Turèll, Villy Sørensen, Piet Hein, Arne Jacobsen, Jørn Utzon, Asger Jorn,
Vilhelm Hammershøi, Thorvald Stauning, Viggo Hørup, Anker Jørgensen, Ritt Bjerregaard, Otto von Bismarck,
Emma Watson, Oscar Wilde, Albert Einstein, Marie Curie, Isaac Newton, Ada Lovelace, Frida Kahlo, Vincent van Gogh, Astrid Lindgren"""


def births(problems):
    table = "https://api.statbank.dk/v1/data/HISB3/CSV?lang=da&" + urllib.parse.quote("BEVÆGELSE") + "=LFT&Tid=*"
    born = {int(year): int(n) for _, year, n in (row.strip().split(";") for row in fetch(table).splitlines()[1:])
            if n.isdigit()}
    header, *rows = (DATA / "births.tsv").read_text(encoding="utf-8").splitlines()
    first, latest = map(int, re.search(r"(\d{4})-(\d{4})", header).groups())
    series = [(sex, list(map(int, numbers.split(",")))) for _, sex, numbers in (row.split("\t") for row in rows)]
    print("year    born    ours  share  boys")
    for year in range(first, latest + 1):
        ours = {s: sum(n[year - first] for sex, n in series if sex == s) for s in "MF"}
        total = sum(ours.values())
        if year not in born:
            print(f"{year}       ?  {total:6}")
            continue
        share, boys = total / born[year], ours["M"] / total
        print(f"{year}  {born[year]:6}  {total:6}  {share:.1%}  {boys:.1%}")
        if not 0.85 < share <= 1 or not 0.5 < boys < 0.53:
            problems.append(f"births in {year}: {share:.1%} of all, {boys:.1%} boys")


def living(problems):
    header, *rows = (DATA / "living.tsv").read_text(encoding="utf-8").splitlines()
    now = {name: [int(x.split(",")[-1]) for x in sexes] for name, *sexes in (row.split("\t") for row in rows)}
    year = re.findall(r"\d{4}", header)[-1]
    table = f"https://api.statbank.dk/v1/data/FOLK1A/CSV?lang=da&Tid={year}K1"
    people = int(fetch(table).splitlines()[1].split(";")[-1])
    total = sum(map(sum, now.values()))
    print(f"\nliving on 1 January {year}: {people}, with one of our names {total} ({total / people:.1%})")
    if not 0.8 < total / people <= 1:
        problems.append(f"{total / people:.1%} of everyone living have one of our names")
    given = {}
    for row in (DATA / "births.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        name, sex, numbers = row.split("\t")
        given[name, sex] = sum(map(int, numbers.split(",")))
    # people move, die and change name, so only what is far off
    odd = [(name, sex, n, now.get(name, [0, 0])["MF".index(sex)]) for (name, sex), n in given.items()
           if n >= 100 and now.get(name, [0, 0])["MF".index(sex)] < n * 0.6]
    print(f"names given to far more babies than have them now: {len(odd)} {odd[:8]}")
    if len(odd) > 20:
        problems.append(f"{len(odd)} names were given to far more than have them")


def people(problems):
    found = {}
    for row in map(json.loads, (DATA / "bearers.jsonl").read_text(encoding="utf-8").splitlines()):
        found[row["name"]] = [who[0] for who in row.get("people", [])]
    expected = [x.strip() for x in EXPECTED.replace("\n", " ").split(",")]
    initials = {"H.C.": "Hans", "N.F.S.": "Nikolaj"}

    def under(who):
        return initials.get(who.split()[0], who.split()[0])
    missing = [x for x in expected if not any(who.startswith(x.rstrip(".")) for who in found.get(under(x), []))]
    print(f"\n{len(expected) - len(missing)} of {len(expected)} well-known people are there")
    if missing:
        print("missing:", *(f"\n  {x}, there are: {', '.join(found.get(under(x), ['nobody']))}" for x in missing))
    if len(missing) > len(expected) * 0.1:
        problems.append(f"{len(missing)} well-known people are missing")


def main():
    problems = []
    for check in (births, living, people):
        check(problems)
    print("\n" + ("\n".join(["PROBLEMS", *problems]) if problems else "all of it makes sense"))
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
