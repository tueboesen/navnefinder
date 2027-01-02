# Licences of the data

The code of Navnefinder is under the AGPL (`../LICENSE`). The files in this folder are not: they come from others, and each keeps
the terms of its source. If you pass them on or change them, follow these.

| File | Source | Terms |
|---|---|---|
| `names.tsv`, `updated.txt` | [Familieretshuset, approved first names](https://familieretshuset.dk/emner/navne/navnelister/godkendte-fornavne/) | **This is our own version and not Familieretshuset's official list.** Their lists may be used and shown in another form than the complete one, if it is made clear that it isn't the official list, and the official one is referred to, for example with a link. |
| `births.tsv` | [Danmarks Statistik, names of newborns](https://www.dst.dk/da/Statistik/emner/borgere/navne/navne-til-nyfoedte) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): name [Danmarks Statistik as the source](https://www.dst.dk/da/Statistik/brug-statistikken/kildeangivelse). Put together from lookups of one name at a time; numbers below 3 are not published and written as 0. |
| `living.tsv` | [Danmarks Statistik, how many have a name](https://www.dst.dk/da/Statistik/emner/borgere/navne/hvor-mange-hedder) | As `births.tsv`. |
| `origins.jsonl` | [Wikipedia](https://www.wikipedia.org) in Danish and English, and [Wiktionary](https://en.wiktionary.org) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Each text has a link to the article it is from, whose history names the authors. Shortened by us. |
| `suggested.tsv` | Origins suggested by AI, without a source (`ai`), or read from the text in `origins.jsonl` (`text`) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `danish.tsv`, `english.tsv` | The same, retold briefly by AI in Danish from the English articles, and the other way round | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `bearers.jsonl` | People: [Wikidata](https://www.wikidata.org) and Wikipedia's [reader statistics](https://dumps.wikimedia.org/other/pageview_complete/). Texts about figures: Wikipedia, each with a link to its article, shortened by us | People: [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Texts: [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
