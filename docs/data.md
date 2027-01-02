# Where the data comes from

The app knows 52,421 names. Everything about them is put together from public sources, and kept in files in [`data/`](../data):

| What you see | Source | File |
|---|---|---|
| The approved names | [Familieretshuset's list of approved first names](https://familieretshuset.dk/emner/navne/navnelister/godkendte-fornavne/). This is our own version, **not the official list** | `names.tsv` |
| Babies given the name each year since 1985 | [Danmarks Statistik](https://www.dst.dk/da/Statistik/emner/borgere/navne/navne-til-nyfoedte) | `births.tsv` |
| How many have the name today | [Danmarks Statistik](https://www.dst.dk/da/Statistik/emner/borgere/navne/hvor-mange-hedder) | `living.tsv` |
| Where the name comes from | [Wikipedia](https://www.wikipedia.org) and [Wiktionary](https://en.wiktionary.org), in Danish and English | `origins.jsonl`, `danish.tsv`, `english.tsv`, `suggested.tsv` |
| Famous people, gods and biblical figures | [Wikidata](https://www.wikidata.org) and Wikipedia | `bearers.jsonl` |

Names given to at least 100 babies also link to [Dansk Navneleksikon](https://ordnet.dk/dnl/), whose texts may not be copied.
The terms of each source are in [data/LICENSE.md](../data/LICENSE.md).

Something wrong about a name? [Tell us](https://github.com/tueboesen/navnefinder/issues/new/choose), or correct the article the app links to.

## What to know about the numbers

- **Small numbers are left out:** Danmarks Statistik never publishes births below 3 a year, so those count as 0. Of living people, 1 means 1 or 2.
- **Spellings count separately**, so Sofie and Sofia each have their own numbers.
- **Many rare names have no origin text.** Only sentences that explain the name are kept, shortened, and every text links to its article.
- **Some texts are written by AI.** When a name given to at least 100 babies was only explained in one of the languages, AI has retold the text in the other. The app
  says so under each, with a link to the article. They are in `danish.tsv` and `english.tsv`.
- **Some origins have no source yet.** For names given to babies in the latest five years where the sources don't say where the name is from, it
  was read out of their text, or suggested by AI. So were all Greenlandic and Albanian names we recognised. Two AI passes worked independently, and only what they agreed on was kept. They are in
  `suggested.tsv`, and the app says so under each that has no source. When `origins.jsonl` has an origin, that is the one used. To correct one,
  change its line.
- **Figures** are only shown where the name itself comes from them, as many names also belong to some unrelated figure.
- **Famous people** are everybody Danish Wikipedia calls by the name: first those read about most in a typical month of five years, with two of eight
  places kept for those most Wikipedias write about ([reader statistics](https://dumps.wikimedia.org/other/pageview_complete/)). Where there is room, people from the English Wikipedia follow.
- **How old is the list?** `updated.txt` has the day it was last the same as the official one, which is shown under Settings. They don't publish a date themselves.

## How it is built

The scripts are in `tools/`, and need only Python. All can be interrupted and go on later.

| Step | Builds | |
|---|---|---|
| 1. `tools/build_names.py` | names, births and living people | takes a few hours, as births can only be looked up one name at a time |
| 2. `tools/build_origins.py` | origins | takes a few hours, as Wikipedia allows about ten questions a minute from tools that don't say who runs them |
| 3. `tools/build_bearers.py` | famous people and figures | after the origins. `tools/readers.py` reads the reader statistics |
| 4. `tools/check_data.py` | nothing, it checks | compares it all with what it wasn't built from: our births are 89-95% of all babies each year (most of the rest probably have names given to 1 or 2 a year), our names cover 96% of everyone living in Denmark, and a list of well-known people must be there |

Smaller updates:

- `python3 tools/build_names.py --check` tells in a few seconds whether the official list has changed.
  GitHub runs it on the first of every month, and opens an issue if it has.
- `python3 tools/build_names.py --living` adds this year's number of living people beside those from before (about ten minutes, every February).
  They only publish the current year's.
- `python3 tools/build_origins.py --texts` puts in `danish.tsv`, `english.tsv` and the corrections at the top of that script, without fetching anything.
- `python3 tools/build_bearers.py --people` rebuilds only the people.

Build it all again after the yearly release in July. None of it needs a change in the code, or a new version of the Android app. To use new data on a server, see [New names](hosting.md#new-names).
