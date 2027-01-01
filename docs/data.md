# The names and what we know about them

The terms of each source are in [LICENSE.md](../data/LICENSE.md).

`tools/build_names.py` builds the names, births and living people in a few hours, because births can only be looked
up one name at a time. `tools/build_origins.py` then builds the origins, and `tools/build_bearers.py` the famous people. All can be interrupted.
Rerun them after the yearly release in July. `python3 tools/build_names.py --check` tells in a few seconds whether the list of
names has changed since.

- `data/names.tsv`: the 52,421 names on
  [Familieretshuset's list of approved first names](https://familieretshuset.dk/emner/navne/navnelister/godkendte-fornavne/).
  This is our own version, **not the official list**. Their terms require saying so and linking to
  theirs.
- `data/updated.txt`: the day our list was last the same as theirs, shown under Settings. They don't publish a date themselves.
- `data/births.tsv`: births per year since 1985 for boys and girls, from
  [Danmarks Statistik](https://www.dst.dk/da/Statistik/emner/borgere/navne/navne-til-nyfoedte).
  They never publish numbers below 3, so those count as 0. Spellings count separately.
- `data/living.tsv`: how many people living in Denmark have the name as a first name, men and women, from
  [Danmarks Statistik](https://www.dst.dk/da/Statistik/emner/borgere/navne/hvor-mange-hedder); 1 means 1 or 2. They only publish this year's
  number, so `python3 tools/build_names.py --living` (about ten minutes, every February) adds it beside those from before.
- `data/origins.jsonl`: origin, related name and a short text, from
  [Wiktionary](https://en.wiktionary.org) and Wikipedia in Danish and English, shortened. This file
  is **CC BY-SA 4.0**, and every text links to its article. Only sentences that explain the name are kept. Many rare names have no entry. (The
  official API has an origin list too, but every entry in it says "missing".)

- `data/danish.tsv`: our own short Danish texts for the most used names that Wikipedia only explains in English, retold from
  the English text they link to (**CC BY-SA 4.0**). `python3 tools/build_origins.py --texts` puts them and the corrections
  at the top of that script into `origins.jsonl` without fetching anything.
- `data/bearers.jsonl`: figures from myths and the Bible, and the best known people with each name, from
  [Wikidata](https://www.wikidata.org) (CC0). The texts about figures are from Wikipedia (**CC BY-SA 4.0**).
  `tools/build_bearers.py` builds it after the origins. Many names are also some unrelated figure's, so a name only gets one
  from where the name itself comes from. People are everybody Danish Wikipedia calls by the name, those read about most in a typical
  month of five years first, with two of eight places kept for those most Wikipedias write about ([reader statistics](https://dumps.wikimedia.org/other/pageview_complete/), CC0, read by `tools/readers.py`), then people from the English one where there is room.
  `--people` rebuilds only them.
- `python3 tools/check_data.py` compares it all with what it wasn't built from: our births are 89-95% of all babies each year (most of the rest probably have names
  given to 1 or 2 a year), our names cover 96% of everyone living in Denmark, and a list of well-known people must be there. Run it after a rebuild.
- Names given to at least 100 babies link to [Dansk Navneleksikon](https://ordnet.dk/dnl/), whose texts may not be copied.

Wikipedia allows about ten questions a minute from tools that don't say who runs them, so a rebuild takes a few hours.
