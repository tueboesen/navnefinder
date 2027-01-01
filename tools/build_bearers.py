#!/usr/bin/env python3
# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""Build data/bearers.jsonl: who has had a name, in myths, in the Bible and in real life.

One JSON object per line, only for names with somebody:
  name     the name
  figures  [{"theme": a key of THEMES, "da" or "en": [text, link to the source]}]
  people   [[who, description in Danish, in English, link]], those Danes read most about first

Who they are comes from Wikidata and Wikipedia's reader statistics (both CC0), the texts about figures from Wikipedia (CC BY-SA 4.0).
Needs data/names.tsv and data/origins.jsonl. Takes about a quarter of an hour; answers are kept in
tools/cache/ until deleted. With --people the figures stay as they are, which saves asking Wikipedia for their texts.
"""
import hashlib
import http.client
import json
import re
import sys
import time

from build_origins import CACHE, ROOT, link, pages, shorten
from fetch import HttpError, fetch
from readers import readers

PEOPLE = 8
WORLD = 2  # of them are kept for those most Wikipedias write about, or history would lose to television
# China in its different ages, Taiwan, Korea and Vietnam
FAMILY_FIRST = {"Q148", "Q29520", "Q865", "Q884", "Q423", "Q881", "Q8733", "Q9903", "Q28179", "Q13426199", "Q8646",
                "Q14773"}
TITLES = {"Prins", "Prinsesse", "Kronprins", "Kronprinsesse", "Dronning", "Kong", "Pave", "Grev", "Grevinde", "Sankt"}
# How many Wikipedias write about somebody: ranges small enough for one question each
KNOWN = ((100, 999), (70, 99), (55, 69), (45, 54), (38, 44), (33, 37), (29, 32), (26, 28), (24, 25),
         (22, 23), (20, 21))

FIGURES = (
    """SELECT DISTINCT ?a WHERE {
         {?a wdt:P361|wdt:P1080|wdt:P2925|wdt:P140 wd:Q128285}
         UNION {?a wdt:P31/wdt:P279? ?t. ?t wdt:P361|wdt:P1080|wdt:P2354 wd:Q128285}
         UNION {?a wdt:P31 wd:Q16513881} }""",
    """SELECT DISTINCT ?a WHERE { VALUES ?t {wd:Q22989102 wd:Q22988604 wd:Q11688446 wd:Q4271324
         wd:Q205985 wd:Q178885 wd:Q16513881 wd:Q23015925 wd:Q20643955} ?a wdt:P31 ?t.
         ?w schema:about ?a; schema:isPartOf <https://en.wikipedia.org/>. }""")

# theme: what Wikidata's description says, and the origins a name must have to be named after them
THEMES = {
    "norse": (r"\bnorse\b|\bæsir\b|vanir|valkyrie|völsung|germanic (hero|myth|god|leg)|nordisk",
              {"nordic", "germanic"}),
    "bible": (r"\bbibl|testament|genesis|gospel|apostle|\bjesus|book of|hebrew|israelite|archangel"
              r"|abraham|judges|samuel|\bmagi\b|christian tradition",
              {"hebrew", "greek", "latin", "arabic", "persian"}),
    "classical": (r"\bgreek\b|\broman\b|trojan|nymph|\bmuse\b|titan|odyssey|iliad|argonaut|olympi",
                  {"greek", "latin"}),
    "celtic": (r"\birish\b|celtic|welsh|fenian|arthurian|gaelic", {"celtic"}),
    "hindu": (r"hindu|buddh|vedic|ramayana|mahabharata|sanskrit", {"indian"}),
}


# Two who share an article, and so aren't found by their own name
SHARED = {"Ask": ("norse", {"da": "Ask og Embla", "en": "Ask and Embla"})}
SHARED["Embla"] = SHARED["Ask"]
# Hebrew, Greek, Arabic and Indian spellings in parentheses say little on a phone
FOREIGN = re.compile(r"\s*\([^()]*[\u0370-\u03ff\u0590-\u07ff\u0900-\u0dff\u1f00-\u1fff][^()]*\)")


def ask(query):
    """[{variable: value}] from Wikidata's query service, cached."""
    query = " ".join(query.split())
    cached = CACHE / hashlib.sha256(query.encode()).hexdigest()
    if not cached.exists():
        for wait in (5, 20, 60, None):
            try:
                raw = fetch("https://query.wikidata.org/sparql", {"query": query, "format": "json"})
                json.loads(raw)
                cached.write_bytes(raw if isinstance(raw, bytes) else raw.encode())
                break
            except (OSError, ValueError, http.client.HTTPException, HttpError) as e:
                if wait is None:
                    raise SystemExit(f"Wikidata keeps failing: {e}")
                time.sleep(wait)
    rows = json.loads(cached.read_text(encoding="utf-8"))["results"]["bindings"]
    return [{k: v["value"].rsplit("/", 1)[-1] if v["type"] == "uri" else v["value"]
             for k, v in row.items()} for row in rows]


def entities(ids, languages=("da", "en", "mul"), links=True):
    """{"id", "labels": {language: text}, "descriptions": the same, "links": {"da" or "en": title}}"""
    ids = sorted(set(ids))
    wanted = ", ".join(f'"{x}"' for x in languages)
    for at in range(0, len(ids), 500):
        found = {}
        items = f"VALUES ?i {{{' '.join(f'wd:{x}' for x in ids[at:at + 500])}}}"
        parts = [f"{{ {items} ?i {what} ?x. FILTER(LANG(?x) IN ({wanted})) BIND('{kind}' AS ?k) }}"
                 for kind, what in (("labels", "rdfs:label"), ("descriptions", "schema:description"))]
        if links:
            parts += [f"{{ {items} ?w schema:about ?i. ?w schema:isPartOf <https://{x}.wikipedia.org/>."
                      f" ?w schema:name ?x. BIND('links' AS ?k) }}" for x in ("da", "en")]
        for row in ask(f"""SELECT ?i ?k (LANG(?x) AS ?l) (STR(?x) AS ?v) WHERE {{
                hint:Query hint:optimizer "None". {" UNION ".join(parts)} }}"""):
            entity = found.setdefault(row["i"], {"id": row["i"], "labels": {}, "descriptions": {},
                                                 "links": {}})
            entity[row["k"]][row["l"]] = row["v"]
        yield from found.values()
        if at % 5000 == 0:
            print(f"wikidata: {at} of {len(ids)}", flush=True)


def value(entity, kind, *languages):
    return next((entity[kind][x] for x in languages if x in entity[kind]), "")


def called(title, names):
    """The approved name an article's title starts with: Svend for "Svend Auken" and for "Prins Svend"."""
    words = re.sub(r"\s*\(.*", "", title).split(" ")
    while len(words) > 1 and words[0] in TITLES:
        words = words[1:]
    return words[0] if words[0] in names else None


def spelled_out(initials, rows, names, found):
    """Puts H.C. Andersen into found as Hans: the one given name he has with that first letter."""
    rows = [row for row in rows if row["p"] in initials]
    labels = {item["id"]: {value(item, "labels", x) for x in ("mul", "en", "da")} & names
              for item in entities({row["i"] for row in rows if re.fullmatch(r"Q\d+", row["i"])}, links=False)}
    for p, title in initials.items():
        fitting = {name for row in rows if row["p"] == p for name in labels.get(row["i"], ()) if name[0] == title[0]}
        if len(fitting) == 1:
            found[p] = (fitting.pop(), title)


def people(names):
    """{name: [[who, danish, english, link]]}, those most read about first.

    Everybody Danish Wikipedia has an article on, by the name it calls them: Wikidata's own given names have
    Svend Tveskæg as Sveinn. That list only tells when the first word is a family name, as in Mao Zedong.
    Names with room left get people from the English one, those most Wikipedias write about first."""
    found, given, family, initials, known = {}, {}, {}, {}, {}
    for row in ask("""SELECT ?p ?t ?s WHERE { ?w schema:isPartOf <https://da.wikipedia.org/>;
            schema:about ?p; schema:name ?t. ?p wdt:P31 wd:Q5; wikibase:sitelinks ?s }"""):
        name, known[row["p"]] = called(row["t"], names), int(row["s"])
        if name:
            found[row["p"]] = (name, row["t"])
        elif re.match(r"\w\.", row["t"]):
            initials[row["p"]] = row["t"]
    for prop, into in (("P735", given), ("P734", family)):
        rows = [row for row in ask(f"""SELECT ?p ?i WHERE {{ hint:Query hint:optimizer "None".
                ?w schema:isPartOf <https://da.wikipedia.org/>. ?w schema:about ?p. ?p wdt:{prop} ?i }}""")]
        if prop == "P735":
            spelled_out(initials, rows, names, found)
        rows = [row for row in rows if row["p"] in found and row["p"] not in initials]
        labels = {item["id"]: {value(item, "labels", x) for x in ("mul", "en", "da")}
                  for item in entities({row["i"] for row in rows if re.fullmatch(r"Q\d+", row["i"])}, links=False)}
        for row in rows:
            into.setdefault(row["p"], set()).update(labels.get(row["i"], ()))
    # Whoever's given name we don't know, and comes from where the family name is first
    unknown, eastern = sorted(p for p, (name, _) in found.items() if name not in given.get(p, ())), set()
    for at in range(0, len(unknown), 1000):
        eastern |= {row["p"] for row in ask(f"""SELECT ?p ?c WHERE {{ hint:Query hint:optimizer "None".
                VALUES ?p {{{" ".join(f"wd:{p}" for p in unknown[at:at + 1000])}}} ?p wdt:P27 ?c }}""")
                    if row["c"] in FAMILY_FIRST}
    found = {p: (name, title) for p, (name, title) in found.items()
             if p in initials or name in given.get(p, ()) or not (name in family.get(p, ()) or p in eastern)}
    read = readers("da.wikipedia", {title for _, title in found.values()}, CACHE)
    best = {}
    for p, (name, title) in found.items():
        best.setdefault(name, []).append((-read[title], p))
    for name, who in best.items():
        first = [p for _, p in sorted(who)]
        if len(first) > PEOPLE:
            world = sorted(first, key=lambda p: -known[p])[:WORLD]
            first = [p for p in first if p not in world][:PEOPLE - WORLD] + world
            first.sort(key=lambda p: -read[found[p][1]])
        best[name] = first

    # the rest of the world, where there is room
    elsewhere = {}  # the item of a name -> {person: how well known}
    for low, high in KNOWN:
        counts = " ".join(map(str, range(low, high + 1)))
        for row in ask(f"""SELECT ?p ?n ?s WHERE {{ hint:Query hint:optimizer 'None'.
                VALUES ?s {{{counts}}} ?p wikibase:sitelinks ?s. ?p wdt:P735 ?n.
                ?p wdt:P31 wd:Q5. }}"""):
            if row["p"] not in found:
                elsewhere.setdefault(row["n"], {})[row["p"]] = int(row["s"])
    others = {}
    for item in entities(elsewhere, links=False):
        for name in {value(item, "labels", x) for x in ("mul", "en", "da")} & names:
            others.setdefault(name, {}).update(elsewhere[item["id"]])
    for name, who in others.items():
        room = PEOPLE - len(best.get(name, ()))
        if room > 0:
            best.setdefault(name, []).extend(sorted(who, key=lambda p: (-who[p], p))[:room * 3])

    about = {p["id"]: p for p in entities(p for ps in best.values() for p in ps)}
    out = {}
    for name, who in best.items():
        for person in (about[p] for p in who if p in about):
            links = person["links"]
            title = found[person["id"]][1] if person["id"] in found else None
            label = re.sub(r"\s*\(.*", "", title) if title else next((
                x for x in (value(person, "labels", "da"), value(person, "labels", "en", "mul"))
                if re.match(re.escape(name) + r"(?![\w-])", x)), "")
            what = [value(person, "descriptions", x) for x in ("da", "en")]
            if label and (title or links.get("en")) and (title or any(what)) and len(out.get(name, ())) < PEOPLE:
                out.setdefault(name, []).append([label, *what, link(
                    "da.wikipedia.org" if title else "en.wikipedia.org", title or links["en"])])
    return out


def figures(names, origins):
    """{name: [{theme, da, en}]}. Many names are also the name of some unrelated figure far away,
    so the name must come from where the figure does."""
    ids = {row["a"] for query in FIGURES for row in ask(query)}
    known = {row["i"]: int(row["s"]) for at in range(0, len(ids), 1000) for row in ask(
        "SELECT ?i ?s WHERE { VALUES ?i {" + " ".join(f"wd:{x}" for x in sorted(ids)[at:at + 1000])
        + "} ?i wikibase:sitelinks ?s }")}
    found = {}
    for item in entities(ids, ("da", "en", "mul", "nb", "sv")):
        text = " ".join(item["descriptions"].values()).lower()
        links = item["links"]
        if not links or re.search(r"family name|given name|surname|\blist\b", text):
            continue
        theme = next((t for t, (words, _) in THEMES.items() if re.search(words, text)), None)
        for name in {value(item, "labels", x) for x in ("da", "en", "mul", "nb", "sv")} & names:
            own = origins.get(name, [])
            own = own[:1] if theme == "hindu" else own  # Ida is Germanic first, and also Indian
            if theme and (not own or set(own) & THEMES[theme][1]):
                found.setdefault((name, theme), []).append(links | {"known": known[item["id"]]})
    for name, (theme, links) in SHARED.items():
        found[name, theme] = [links | {"known": 0}]
    texts = {}
    for site in ("da", "en"):
        titles = {x[site] for all_links in found.values() for x in all_links if site in x}
        for page in pages(f"{site}.wikipedia.org", titles, 20, prop="extracts", exintro="1",
                          explaintext="1", exlimit="20"):
            if page.get("extract"):
                texts[site, page["title"]] = [shorten(FOREIGN.sub("", page["extract"]), 450),
                                              link(f"{site}.wikipedia.org", page["title"])]
    out = {}
    for (name, theme), all_links in sorted(found.items()):
        # several with the same name: one whose article uses it, and then the best known
        def about(links, name=name):
            told = {x: texts[x, links[x]] for x in ("da", "en") if (x, links.get(x)) in texts}
            return told, (bool(told), any(name in t[:300] for t, _ in told.values()), links["known"])
        best = max(map(about, all_links), key=lambda a: a[1])[0]
        if best:
            out.setdefault(name, []).append({"theme": theme} | best)
    return out


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    names = {line.split("\t")[0] for line in
             (ROOT / "data" / "names.tsv").read_text(encoding="utf-8").splitlines()}
    origins = {row["name"]: row.get("origins", []) for row in map(json.loads, (
        ROOT / "data" / "origins.jsonl").read_text(encoding="utf-8").splitlines())}
    if "--people" in sys.argv[1:]:  # leaves the figures as they are
        legends = {row["name"]: row["figures"] for row in map(json.loads, (
            ROOT / "data" / "bearers.jsonl").read_text(encoding="utf-8").splitlines()) if "figures" in row}
    else:
        legends = figures(names, origins)
    real = people(names)
    rows = [{"name": name, "figures": legends.get(name), "people": real.get(name)}
            for name in sorted(legends.keys() | real.keys())]
    (ROOT / "data" / "bearers.jsonl").write_text("".join(
        json.dumps({k: v for k, v in row.items() if v}, ensure_ascii=False) + "\n"
        for row in rows), encoding="utf-8")
    print(f"wrote {len(rows)} names: {len(legends)} with figures, {len(real)} with people")


if __name__ == "__main__":
    main()
