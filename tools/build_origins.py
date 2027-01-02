#!/usr/bin/env python3
# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""Build data/origins.jsonl: where names come from, from Wiktionary and Wikipedia (CC BY-SA 4.0).

One JSON object per line, only for names something is known about:
  name     the name
  origins  keys of ORIGINS below, for the filter
  of       the name this one is a form of
  text     {"da" or "en": [text, link to the source]}

Needs data/names.tsv. Takes about ten minutes; answers are kept in tools/cache/ until deleted.
"""
import hashlib
import http.client
import json
import pathlib
import re
import sys
import time
import urllib.parse

from fetch import HttpError, fetch

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "tools" / "cache" / "wiki"
# Corrections, found by reading the most used names: not a form of that name, ...
WRONG = {("Anne", "Anders"), ("Ali", "Alison"), ("Liam", "Bill"), ("Mila", "Milagros"), ("Sami", "Samantha"),
         ("Levi", "Levente"), ("Nana", "Ana"), ("Alan", "Elon"), ("Kai", "Katharina"), ("Eda", "Eduard"),
         ("Ryan", "Rhian"), ("Melina", "Amelia"), ("Melia", "Amelia"), ("Aura", "Aurelia"), ("Sasha", "Natasha"),
         ("Ibrahim", "Ibraim"), ("Ahmad", "Akhmad"), ("Emilio", "Emily"), ("Emilia", "Emily"), ("Emily", "Emelie"),
         ("Caya", "Acadia"), ("Vilda", "Vilém"), ("Naya", "Anaya"), ("Miro", "Delmiro"), ("Jake", "Jaakko")}
# ... explained as another word, ...
OTHER_WORD = {"Medina", "Aura"}
# ... or from somewhere else
COMES_FROM = {"Saga": ["nordic"], "Thor": ["nordic"], "Alba": ["latin"], "Rie": ["hebrew"], "Mia": ["hebrew"],
              "Josephine": ["hebrew"], "Rita": ["greek"]}
PAUSE = 0.3  # seconds between questions, or they start refusing

# filter key: words in Wiktionary's "from=" and in Wikipedia's category names
ORIGINS = {
    "nordic": "old norse|norse|danish|swedish|norwegian|icelandic|faroese|scandinavian|nordic"
              "|north germanic",
    "germanic": "germanic|german|old english|english|old high german|dutch|frisian|low german"
                "|west frisian|frankish|gothic|old saxon|anglo-saxon|luxembourgish",
    "hebrew": "hebrew|biblical hebrew|yiddish|aramaic|jewish",
    "greek": "greek|ancient greek",
    "latin": "latin|roman|late latin",
    "romance": "french|old french|italian|spanish|portuguese|catalan|romanian|occitan|galician"
               "|basque|norman",
    "celtic": "celtic|irish|old irish|middle irish|scottish gaelic|scottish|welsh|breton|cornish"
              "|gaulish|gaelic|manx|brythonic",
    "slavic": "slavic|proto-slavic|russian|polish|czech|slovak|serbian|croatian|serbo-croatian"
              "|bulgarian|ukrainian|slovene|macedonian|old church slavonic|bosnian|belarusian"
              "|slavic languages",
    "baltic": "finnish|estonian|latvian|lithuanian|finnic|hungarian|sami|baltic",
    "albanian": "albanian|illyrian",
    "greenlandic": "greenlandic|inuit|inuktitut",
    "arabic": "arabic|quranic|islamic",
    "persian": "persian|iranian|old persian|avestan|kurdish|pashto|middle persian",
    "turkic": "turkish|turkic|ottoman turkish|azerbaijani|kazakh|uzbek|tatar|mongolian",
    "indian": "sanskrit|hindi|tamil|indian|punjabi|bengali|urdu|telugu|marathi|gujarati|malayalam"
              "|kannada|hindu|nepali|sinhalese|sri lankan",
    "eastasian": "japanese|chinese|korean|vietnamese|thai|filipino|indonesian|malay|javanese",
    "african": "african|swahili|yoruba|igbo|amharic|somali|akan|zulu|hausa|ge'ez|ethiopian|berber"
               "|shona|xhosa|egyptian",
}
# Living neighbours a name often just passed through (Norwegian Aksel is "from Danish", but the name
# is Hebrew): only believed when nothing older is known.
PASSED_THROUGH = set("danish swedish norwegian icelandic faroese scandinavian english german dutch "
                     "french italian spanish portuguese russian polish finnish estonian".split())
WORD_TO_ORIGIN = {w: k for k, words in ORIGINS.items() for w in words.split("|")}
# which language section to believe first
SECTIONS = ["da", "no", "nb", "nn", "sv", "is", "fo", "en", "de", "nl", "fr"]
SECTION_NAMES = {"da": "Danish", "no": "Norwegian", "nb": "Norwegian Bokmål",
                 "nn": "Norwegian Nynorsk", "sv": "Swedish", "is": "Icelandic", "fo": "Faroese",
                 "en": "English", "de": "German", "nl": "Dutch", "fr": "French"}
LANGUAGES = {
    "da": "Danish", "sv": "Swedish", "no": "Norwegian", "nb": "Norwegian", "is": "Icelandic",
    "non": "Old Norse", "gem-pro": "Proto-Germanic", "gmq": "North Germanic", "gem": "Germanic",
    "de": "German", "goh": "Old High German", "gmh": "Middle High German", "nds": "Low German",
    "gml": "Middle Low German", "nl": "Dutch", "dum": "Middle Dutch", "fy": "West Frisian",
    "en": "English", "enm": "Middle English", "ang": "Old English", "osx": "Old Saxon",
    "frk": "Frankish", "la": "Latin", "LL.": "Late Latin", "ML.": "Medieval Latin",
    "la-lat": "Late Latin", "la-med": "Medieval Latin", "grc": "Ancient Greek", "el": "Greek",
    "grc-koi": "Koine Greek", "he": "Hebrew", "hbo": "Biblical Hebrew", "arc": "Aramaic",
    "ar": "Arabic", "fa": "Persian", "peo": "Old Persian", "tr": "Turkish", "fr": "French",
    "fro": "Old French", "it": "Italian", "es": "Spanish", "pt": "Portuguese", "ru": "Russian",
    "pl": "Polish", "cs": "Czech", "sla-pro": "Proto-Slavic", "sla": "Slavic", "ga": "Irish",
    "sga": "Old Irish", "mga": "Middle Irish", "gd": "Scottish Gaelic", "cy": "Welsh",
    "br": "Breton", "fi": "Finnish", "et": "Estonian", "hu": "Hungarian", "sa": "Sanskrit",
    "hi": "Hindi", "fo": "Faroese", "ine-pro": "Proto-Indo-European", "lt": "Lithuanian",
    "lv": "Latvian", "gmw-pro": "Proto-West Germanic", "sh": "Serbo-Croatian", "ur": "Urdu",
    "gmq-oda": "Old Danish", "gmq-osw": "Old Swedish", "ja": "Japanese", "akk": "Akkadian"}


def api(site, **params):
    """A cached MediaWiki API call."""
    params = {"action": "query", "format": "json", "formatversion": "2"} | params
    if site != "www.wikidata.org":  # there it is about edits waiting to be indexed
        params["maxlag"] = "5"
    query = urllib.parse.urlencode(sorted(params.items()))
    cached = CACHE / hashlib.sha256(f"{site}?{query}".encode()).hexdigest()
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    for wait in [5] * 60 + [None]:  # maxlag: their servers are busy, so wait our turn
        try:
            data = json.loads(fetch(f"https://{site}/w/api.php", params))
            if "error" not in data:
                cached.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                time.sleep(PAUSE)
                return data
            problem = data["error"]
        except (OSError, http.client.HTTPException, HttpError) as e:
            problem = e
        if wait is None:
            raise SystemExit(f"{site} keeps failing: {problem}")
        if getattr(problem, "status", 0) == 429:  # too fast for them
            wait = max(problem.wait, 30)
            print(f"{site} asks us to wait {wait} seconds", flush=True)
        time.sleep(wait)


def pages(site, titles, size, **params):
    """Yields every page, with continued parts merged."""
    titles = sorted(titles)
    for at in range(0, len(titles), size):
        merged, more = {}, {}
        while more is not None:
            data = api(site, titles="|".join(titles[at:at + size]), **params, **more)
            for page in data.get("query", {}).get("pages", ()):
                old = merged.setdefault(page["title"], page)
                if old is not page:
                    for key in ("revisions", "extract"):
                        if key in page:
                            old[key] = page[key]
                    old.setdefault("categories", []).extend(page.get("categories", ()))
            more = data.get("continue")
        yield from merged.values()
        if at // size % 100 == 0:
            print(f"{site}: {at} of {len(titles)}", flush=True)


def members(site, category):
    more = {}
    while more is not None:
        data = api(site, list="categorymembers", cmtitle=category, cmlimit="500",
                   cmnamespace="0", **more)
        yield from (m["title"] for m in data["query"]["categorymembers"])
        more = data.get("continue")


# ---------- Wiktionary ----------

TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")


def split(template):
    """(name, [positional arguments], {named arguments})"""
    parts = [p.strip() for p in template.split("|")]
    named = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
    return parts[0], [p for p in parts[1:] if "=" not in p], {k.strip(): v.strip()
                                                             for k, v in named.items()}


def term(args, named, at):
    """How Wiktionary shows a word: itself, transliteration and gloss."""
    word = args[at + 1] if len(args) > at + 1 and args[at + 1] else \
        args[at] if len(args) > at else ""
    gloss = named.get("t") or named.get("gloss") or (args[at + 2] if len(args) > at + 2 else "")
    if word in ("-", ""):
        return f"“{gloss}”" if gloss else ""
    word = word.lstrip("*") if not word.startswith("*") else word
    extra = [x for x in (named.get("tr", "").strip("-"), f"“{gloss}”" if gloss else "") if x]
    return word + (f" ({', '.join(extra)})" if extra else "")


def expand(match):
    """The plain text of one template, or a marker that makes us drop the whole text."""
    name, args, named = split(match.group(1))
    if name in ("m", "l", "mention", "link", "m+", "cog", "cognate", "noncog", "ncog"):
        lang = LANGUAGES.get(args[0]) if args else None
        if name in ("m", "l", "mention", "link"):
            return term(args, named, 1)
        return f"{lang} {term(args, named, 1)}".strip() if lang else "\0"
    if name in ("der", "bor", "inh", "derived", "borrowed", "inherited", "uder", "der+", "bor+",
                "inh+", "lbor", "slbor"):
        lang = LANGUAGES.get(args[1]) if len(args) > 1 else None
        lead = {"bor+": "Borrowed from ", "inh+": "Inherited from ", "der+": "Derived from "}
        return lead.get(name, "") + f"{lang} {term(args, named, 2)}".strip() if lang else "\0"
    if name in ("af", "affix", "compound", "com", "suffix", "prefix", "suf", "pre", "surf"):
        words = args[1:]
        glosses = [named.get(f"t{i}") for i in range(1, len(words) + 1)]
        return " + ".join(w + (f" (“{g}”)" if g else "") for w, g in zip(words, glosses))
    if name in ("w", "W", "lang", "gloss", "gl", "q", "qualifier", "taxlink"):
        text = args[-1] if args else ""
        return f"({text})" if name in ("gloss", "gl", "q", "qualifier") else text
    if name in ("C.", "c.", "circa"):
        return "c. " + (args[0] if args else "")
    if name in ("etymid", "senseid", "root", "attention", "rfe", "wp", "wikipedia", "PIE root",
                "wikisource", "anchor", "dercat", "rfv-etym", "tlb", "word", "topics", "cln"):
        return ""
    return "\0"


def plain(wikitext):
    text = re.sub(r"<!--.*?-->|<ref[^>/]*/>|<ref.*?</ref>|\[\[(File|Image):[^\]]*\]\]", "",
                  wikitext, flags=re.S)
    for _ in range(4):
        text = TEMPLATE.sub(expand, text)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"'{2,}|<[^>]+>", "", text)
    text = re.sub(r"&nbsp;|\s+", " ", re.sub(r"^[*#:]+\s*", "", text, flags=re.M)).strip()
    text = re.sub(r"\s+([,.;)])", r"\1", text)
    if any(c in text for c in "\0{}[]|") or len(text) < 12:
        return ""
    return text


def from_wiktionary(text):
    """(root origins, origins it passed through, name it is a form of, etymology)"""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    found = {}
    for template in re.findall(r"\{\{((?:given name|name translit)\|[^{}]*)\}\}", text):
        _, args, named = split(template)
        if args:
            found.setdefault(args[0], []).append(named)
    order = [s for s in SECTIONS if s in found] + sorted(set(found) - set(SECTIONS))
    roots, passed, base = [], [], ""
    for lang in order:
        for named in found[lang]:
            for source in re.split(r"[,<]", named.get("from", "").lower()):
                source = re.sub(r"\s+languages?$", "", source.strip())
                if source in WORD_TO_ORIGIN and not (roots and source not in PASSED_THROUGH
                                                     and lang != rooted):
                    if source in PASSED_THROUGH:
                        passed.append(WORD_TO_ORIGIN[source])
                    else:
                        roots.append(WORD_TO_ORIGIN[source])
                        rooted = lang  # the closest language that knows
            for key in ("varof", "dimof", "var", "dim", "eq") if not base else ():
                target = re.sub(r"<.*", "", named.get(key, "").split(",")[0]).strip("[] ")
                target = target.split(":")[-1]
                if re.fullmatch(r"[^\W\d_][\w'’-]+", target):
                    base = base or target
    etymology = ""
    for lang in order:
        section = re.search(rf"^=={SECTION_NAMES.get(lang, chr(0))}==\s*$(.*?)(?=^==[^=]|\Z)",
                            text, re.S | re.M)
        for body in re.findall(r"^===+Etymology[^=]*===+\s*$(.*?)(?=^==|\Z)",
                               section.group(1) if section else "", re.S | re.M):
            etymology = etymology or plain(body)
            if not roots:
                for code in re.findall(r"\{\{(?:der|inh|bor|uder)\+?\|[^|{}]*\|([^|{}]+)\|", body):
                    word = LANGUAGES.get(code, "").lower()
                    if word in WORD_TO_ORIGIN and word not in PASSED_THROUGH:
                        roots.append(WORD_TO_ORIGIN[word])
    return list(dict.fromkeys(roots)), list(dict.fromkeys(passed)), base, etymology


# ---------- Wikipedia ----------

ABOUT_NAME = {
    "da": re.compile(r"(drenge|pige|for|mands|kvinde|unisex)-?\s?(for)?navn|\bnavn\b", re.I),
    "en": re.compile(r"\b(given|first|personal|male|female|masculine|feminine|unisex|girl's|boy's)"
                     r"[\w\s,/-]{0,40}\bname\b|\bis a [\w\s,/-]{0,40}name\b", re.I)}
CATEGORY = re.compile(
    r"Category:(?:(?P<a>.+?)(?:-language)? (?:masculine |feminine |unisex )?given names"
    r"|(?:Given n|N)ames of (?P<b>.+?)(?: language)? origin)$")
CATEGORIES = {
    "da": ["Kategori:Drengenavne", "Kategori:Pigenavne", "Kategori:Unisexnavne",
           "Kategori:Fornavne"],
    "en": ["Category:Given names", "Category:Masculine given names",
           "Category:Feminine given names", "Category:Unisex given names"]}


# Wikipedia's notes to readers and editors: at the start, except the one about missing sources
NOTES = re.compile(
    r"^(\s*(Der er for få eller ingen kildehenvisninger i denne artikel.*?fremføres i artiklen\."
    r"|For [^.]*, se [^.]*\.|\(Se også [^)]*\)|se også maria \(hav\)|Ikke at forveksle med [^.]*\."
    r"|Denne artikel (omhandler|bør) [^.]*\.|Opslagsordet har også [^.]*\."
    r"|see also [^.]*\.|For the surname and given name, see [^.]*\.)\s*)+"
    r"|\s*Der er for få eller ingen kildehenvisninger i denne artikel.*?fremføres i artiklen\.")


def shorten(text, limit=700):
    text = re.sub(r"\s*\((?:[^()]*(?:IPA|\[|udtal|pronounced)[^()]*)\)", "", text)
    text = re.sub(r"\(\s*[;,]?\s*\)", "", re.sub(r"\s+", " ", text)).strip()
    text = NOTES.sub("", text)
    if len(text) <= limit:
        return text
    cut = max(text.rfind(end, 0, limit) for end in (". ", "! ", "? "))
    return text[:cut + 1] if cut > 80 else text[:limit].rsplit(" ", 1)[0] + " …"


# Who is called it is for build_bearers.py, and how many for births.tsv
BEARERS = re.compile(
    r"(?:\b(?:(?:Some |Other |Many )?(?:[Nn]otable|[Ff]amous|[Ww]ell-known) (?:\w+ ){0,3}(?:include|with)\b"
    r"|(?:Notable |Famous |Historical )?(?:[Pp]eople|[Pp]ersons|[Bb]earers|[Ii]ndividuals|[Tt]hose)"
    r"(?: \w+){0,2} (?:with|named|called|who (?:have|bear|share))\b[^.]{0,80}?(?:include|are|:)"
    r"|(?:The name |[Ii]t |and |,? which )?(?:may|can|could|might)(?: also)? refer to)"
    r"|\b(?:Kendte|Berømte|Kendt) (?:\w+ ){0,3}(?:med navnet|er|ved navn|inkluderer)\b).*", re.S)
COUNTS = re.compile(r"Danmarks Statistik|\b(?:bærer|bæres|hedder|bar|hed|båret|bærere|personer)\b.*\d"
                    r"|\d.*\b(?:danskere|personer|bærer|hedder)\b|\bcensus\b|\branked?\b|most popular"
                    r"|most common|(?:fik|med) navnet|\bpopularity\b|popular (?:given |baby )?name|mest populære", re.I)
EXPLAINS = re.compile(
    r"\bmean|betyd|\bderiv|stamme[rt]|\bfrom\b|compos|afled|kommer af|opstå|goddess|\bgods?\b|gud|myth|mytol"
    r"|dannet|sammensat|\bforms? of|form af|varia|short for|kort(?:form| for)|kælenavn|diminutive"
    r"|\borigin|oprinde|hypocor|equivalent|version|cognate|bibel|bibl|opkaldt|named after|latin|græsk"
    r"|hebra|oldnord|germansk|arabisk|element|related to|svarer til", re.I)
ENDS = re.compile(r"(?<=[^\W\d_]{3}[.!?])\s+(?=[A-ZÆØÅ“\"\d])|(?<=[)\"”][.!?])\s+(?=[A-ZÆØÅ])")


def meaning(text):
    """Only the sentences that tell where a name comes from; nothing if none do."""
    text = re.sub(r"\s+", " ", text).strip()
    left = re.sub(r",? which$", "", BEARERS.sub("", text).strip(" ,;"))
    if left != text and EXPLAINS.search(left) and re.search(r"[\w)”\"]$", left):
        left += "."  # the list was the end of a sentence that says something
    text = left
    sentences = [x.strip() for x in ENDS.split(text) if x.strip()]
    while sentences and not re.search(r"[.!?)”\"]$", sentences[-1]):  # cut off in the middle
        sentences.pop()
    kept = [x for x in sentences if not COUNTS.search(x)]
    return " ".join(kept) if any(EXPLAINS.search(x) for x in kept) else ""


# Wiktionary's shorthand, which doesn't say of what: "Clippings + -y"
SHORTHAND = re.compile(r"(?:Diminutive|Clipping)s? \+ -?\w+\.?")
# What is left in a bracket when the pronunciation is taken out: "(; Greek: Χλόη)", "(, , or US: )"
NO_SOUND = re.compile(r"(?<=\()\s*(?:(?:or|US:?|UK:?|British|English:)(?=\s*(?:[,;)]|or\b|US\b|British\b))|[,;](?=[\s)])|\s)+")
# The start of a list that isn't there, or a sentence without its end
UNFINISHED = re.compile(r"^(?:\w+|Among the|A list of|The nationality of|The following are|Popular family history groups(?: and)?)\.$"
                        r"|\b(?:is|are) a list of\.$|^The following (?:are|is)\b.*\b(?:are|of)\.$|^Following is\b"
                        r"|\bthe following people\b|\bin English is\s?\.$|\brefer to List of\b")


def tidy(text):
    """Takes out what is left of things that are not text. Doing it again changes nothing."""
    if SHORTHAND.fullmatch(text):
        return ""  # the name it is a form of says more
    text = re.sub(r"\s*\[(?:\d+|citation needed)\]|'{2,}|\s*\(“[mf]”\)", "", text)
    text = re.sub(r"\s*\(\s*\)", "", NO_SOUND.sub("", text))
    text = re.sub(r", in English pronounced or ,", ",", re.sub(r" The name is pronounced as ,[ ,]*or ?\.", "", text))
    text = re.sub(r"\s+([,;](?=\s)|[.)](?=\s|$))", r"\1", text)
    text = re.sub(r",?(?: and)?,?\.$", ".", text) if re.search(r"(?:,| and)\.$", text) else text
    text = re.sub(r",\.(?=\s)", ".", text)
    sentences = ENDS.split(text)
    while len(sentences) > 1 and (UNFINISHED.search(sentences[-1])
                                  or sentences[-1].count("(") > sentences[-1].count(")")):
        sentences.pop()
    return " ".join(sentences)


def link(site, title):
    return f"https://{site}/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"


def wikipedia(lang, names):
    """{name: (text, link, origins)} for the articles about names."""
    site, titles = f"{lang}.wikipedia.org", {}
    for category in CATEGORIES[lang]:
        for title in members(site, category):
            name = re.sub(r"\s*\([^)]*\)$", "", title)
            if name in names and (name not in titles or title != name):
                titles[name] = title
    by_title = {t: n for n, t in titles.items()}
    out = {}
    for page in pages(site, by_title, 20, prop="extracts|categories", exintro="1",
                      explaintext="1", exlimit="20", cllimit="max"):
        text = page.get("extract", "")
        if page["title"] not in by_title or not ABOUT_NAME[lang].search(text[:400]):
            continue
        origins = []
        for category in page.get("categories", ()):
            m = CATEGORY.match(category["title"])
            key = m and WORD_TO_ORIGIN.get((m["a"] or m["b"]).lower())
            if key and m["b"]:  # "of X origin" is about origin, "X given names" only about use
                origins.append(key)
        out[by_title[page["title"]]] = (shorten(meaning(NOTES.sub("", text))), link(site, page["title"]),
                                        sorted(set(origins)))
    return out


def write(rows):
    """Corrects the rows, adds our own texts (marked with a 1) where a language has none, and saves them."""
    ours = {}
    for lang, file in (("da", "danish.tsv"), ("en", "english.tsv")):
        lines = (ROOT / "data" / file).read_text(encoding="utf-8").splitlines()
        ours[lang] = dict(line.split("\t") for line in lines if not line.startswith("#"))
    out = []
    for row in rows:
        name, text = row["name"], dict(row.get("text", {}))
        if name in OTHER_WORD:
            text = {}
        text = {lang: [tidy(found[0]), *found[1:]] for lang, found in text.items() if tidy(found[0])}
        text = {lang: found for lang, found in text.items() if len(found) == 2}  # without ours from last time
        for lang, other in (("da", "en"), ("en", "da")):
            if name in ours[lang] and lang not in text and len(text.get(other, ())) == 2:
                text[lang] = [ours[lang][name], text[other][1], 1]
        base = row.get("of", "")
        row = {"name": name, "origins": COMES_FROM.get(name, row.get("origins")),
               "of": "" if (name, base) in WRONG else base, "text": text}
        if any(row[k] for k in ("origins", "of", "text")):
            out.append(json.dumps({k: v for k, v in row.items() if v}, ensure_ascii=False))
    (ROOT / "data" / "origins.jsonl").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"wrote {len(out)} names")


def main():
    if "--texts" in sys.argv:  # only the corrections and our own texts, nothing is fetched
        rows = (ROOT / "data" / "origins.jsonl").read_text(encoding="utf-8").splitlines()
        return write([json.loads(row) for row in rows])
    CACHE.mkdir(parents=True, exist_ok=True)
    names = {line.split("\t")[0] for line in
             (ROOT / "data" / "names.tsv").read_text(encoding="utf-8").splitlines()}
    danish, english = wikipedia("da", names), wikipedia("en", names)
    known = {}
    for page in pages("en.wiktionary.org", names, 50, prop="revisions", rvprop="content",
                      rvslots="main"):
        text = page["revisions"][0]["slots"]["main"]["content"] if "revisions" in page else ""
        if "{{given name|" in text:
            known[page["title"]] = from_wiktionary(text)

    def origins_of(name, seen=()):
        """The name's own roots, else Wikipedia's, else those of the name it is a form of, and
        only then a language it passed through."""
        roots, passed, base, _ = known.get(name, ([], [], "", ""))
        roots = roots or english.get(name, ("", "", []))[2]
        if not roots and base and base not in seen:
            roots = origins_of(base, (*seen, name))
        return roots or passed

    rows = []
    for name in sorted(names):
        _, _, base, etymology = known.get(name, ([], [], "", ""))
        origins = origins_of(name)
        text = {}
        if name in danish and danish[name][0]:
            text["da"] = danish[name][:2]
        if name in english and english[name][0]:
            text["en"] = english[name][:2]
        elif etymology:
            text["en"] = [shorten(etymology), link("en.wiktionary.org", name)]
        base = base if base != name else ""
        row = {"name": name, "origins": origins, "of": base, "text": text}
        if origins or base or text:
            rows.append({k: v for k, v in row.items() if v})
    write(rows)


if __name__ == "__main__":
    main()
