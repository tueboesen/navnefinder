# Navnefinder

Find a baby name together. A phone web app that shows the approved Danish first names one at a
time; everyone in the group answers yes, maybe or no. In Danish and English.

![A name to answer, where Freja comes from, how many have been given the name, and how far the group is](docs/screenshots.png)

Free software without accounts, ads or tracking. Names and answers are encrypted on the phones, so the server can't read them. You run it yourself: one Python file and SQLite, no dependencies.

    git clone https://github.com/tueboesen/navnefinder && cd navnefinder
    docker compose -f compose.example.yml up -d --build

Then open <http://localhost:8080> on the same computer and start a group. Phones need HTTPS. See [Run it](#run-it) before you let others in.

- Choose boy, girl or both (unisex names are always included), and invite the others, each with a link of their own. A new
  group starts on the rules, then the people, then the names.
- **One person is in charge** of the group: invites, renames and removes people (with their answers), sets the rules, and can let others
  invite too or hand the group over. Each has a list of their own devices, and can add or log out one.
- **No** removes a name for the whole group. When **everyone** says yes, it's a match.
- The app keeps who answered what, and when, including changed answers. Whoever starts the group
  chooses, then or later, whether members see each other's answers after answering themselves (the
  default), always, or never.
- Filters for the whole group, set by the one who made it (if they leave, by the member who has been there
  longest). The order of the names is each member's own. The rules page only switches filters on and off,
  and changes count at once. Eight
  are ready-made: hide rare names (at most 3 babies in total since 1985), only names in use now,
  hide the most popular, only short names, only Nordic names, and hide double names, special
  letters or unisex names. Each tells how many names it hides.
- **Simple filters** of your own are made from conditions: number of babies (in total,
  every year or some year of a period), length, starts with, ends with, contains, origin, unisex,
  accents, double names. All of them must fit, or at least one.
- **Composite filters** put other filters together: ready-made ones, your own, or other composite ones, with and, or, not, "exactly one of"
  and parentheses. The expression is drawn as it is read, `((a AND b) OR (c OR (d AND e)))`, and you tap the part you want to change, or type it
  yourself: it is drawn as you type, and can only be saved when it makes sense. When a
  filter is changed, those made from it follow. The number of names left updates as you go.
- The progress page lists the names by where they stand, and shows how far the group is, the names left day by day, and when you will be through
  at your speed over the last week.
- **Search** looks up any name the filters let through, or all names, to answer it on the spot, tells when a name isn't approved, and lists
  all names alphabetically with a jump to each letter.
- **Undo** takes back up to your last five answers, one at a time.
- The **i** on each name opens where it comes from (with the god or biblical figure it is known from), famous people
  with the name, and two graphs: babies given the name each year, and its rank among the boys' or girls' names.
- **Installs on the home screen** from the browser, with instructions under Settings. When a new version
  has been fetched, the app says so and changes to it at a tap, or by itself the next time it opens.
- **Everybody can save the whole group** to a file and make a new group from it, here or on another server: choose who you
  are, rename people and leave some out. So a group never depends on the one in charge, nor on a server.
- **Works without a connection.** Everything happens on the phone and is synchronised when possible.

### Which name comes next

- **Nobody does the same work twice.** Every name has a fixed "first reader" in the group, worked out
  from the name and the members alone, so phones agree on it without talking. Each member gets their
  own part first, in their own order, so two offline phones share no names until one is through its
  part. That one then goes on from the far end of the other's order. What is left after that is to
  answer the names the others liked. When someone joins, they take a share from each and nothing else moves.
- Within your part the order is **random**, **popular** (a random draw where a name given to twice as many
  babies in the chosen period is twice as likely to come next), **alphabetical** or **smart**.
- **Names others like** are mixed into every order but the alphabetical one, because only those can become matches. The
  chance that the next card is one starts at 5% and rises by 1.5 points for every other name shown
  since the last one, to at most 60%. A yes weighs three times as much as a maybe. The card doesn't
  say so, unless the group always shows answers.
- **Smart** learns from everyone's answers which features the group likes: beginning, ending,
  vowels, length, syllables, popularity and origin. A growing share of the cards, up to 80%, is
  drawn from the 100 best matches; the rest stay random so the group isn't locked into one style.

The numbers are constants in `web/logic.js`.

## Run it

    python3 server.py            # http://127.0.0.1:8080, needs only Python 3.10 or newer
    docker compose -f compose.example.yml up -d --build # or in Docker, on port 8080

| Variable | Default | |
|---|---|---|
| `HOST`, `PORT` | `127.0.0.1`, `8080` | `0.0.0.0` in the Docker image |
| `DB_PATH` | `state/faellesnavn.db` | SQLite, the only state (`/state` in Docker) |
| `DATA_DIR` | `data` | the name files |
| `TRUST_PROXY` | `0` | how many reverse proxies stand in front, each adding to `X-Forwarded-For`; the last also sets `X-Forwarded-Proto` |
| `START_CODES` | none | `1`: starting a group takes a code, made on `/admin` or taken from the free places. Otherwise anyone can start one. Joining only takes an invitation |
| `FREE_PLACES` | 0 | how many groups may be started with a code people fetch themselves, until another number is chosen on `/admin` |
| `ADMIN_PASSWORD` | none | turns on the page `/admin`. Choose a long one: ten wrong guesses close it for ten minutes |
| `PRIVACY_CONTACT` | none | who runs the server and how to reach them, shown on `/privacy`. Set it before others use your server |
| `PRIVACY_NOTES_DA`, `PRIVACY_NOTES_EN` | none | what is special about your server, shown there too: access logs, proxies, who else handles the data |
| `SOURCE_URL` | this project on GitHub | where the link to the source code under Settings goes. **Set it if you have changed the code** |
| `LOG_LEVEL` | `INFO` | |

**It needs HTTPS:** browsers only encrypt on a safe connection, or on `localhost`.

## How it synchronises

The phone keeps the names, its own answers and the others' in IndexedDB, and works on those. The
server only keeps the groups and a log of answers.

- An answer gets a random id and a time, and is **saved on the phone before it is sent**. It goes out a
  second later. While the app is open it also looks for news every 30 seconds, and on opening and
  when the connection returns. Under Settings you can choose
  every 1, 5 or 15 minutes, every hour, once a day, after 5, 10 or 50 answered names (and on opening) or only by hand instead, and Wi-Fi only where the browser can tell. A web
  app can't do this while it is closed, so an interval that ran out is caught up on when it opens. The page shows
  when it last synchronised and how many names you have answered since.
- `POST /api/sync` sends new answers and changed settings, and returns what is new since last time.
  Sending twice does no harm. For each member and name, and for each setting, the newest wins.
- **If the server loses data**, the phones notice and send their own answers again. If it no longer
  knows the phone at all, the answers stay, and move along when you use an invitation or start a new one.
- **If the phone loses its data**, everything comes back from the server, as long as you have another device, the recovery code, or a new link from whoever is in charge.

Limits: 10 members, 30 own filters, 160 KB of sealed filters per group, 200,000 answers per member, 2 GB of database. Groups nobody has used for 12 months are deleted (checked every day; the app and `/privacy` say so).

### Administration

With `ADMIN_PASSWORD` set, `/admin` shows what follows.

**Start codes** (with `START_CODES=1`): a personal code, or a link with it, starts one group within 30 days. It is shown once; the
server keeps a hash. It counts as used when the new group has synchronised, so a lost reply doesn't cost it. Which group it was used for
isn't kept.

**Signup**: anyone can fetch a free code while there are places, at most 3 a day for one address. An unused one holds its place for 7 days;
a used one holds it for good. The number of places can be changed at any time, and 0 closes the signup. `App.signup` is where a payment would fit.

**Traffic and storage**: requests and bytes per day and kind, and the size of the database, for the last 30 days. Only sums are kept
(400 days), never who. They count contents, not headers, and not what a proxy answers by itself.

**Groups**: a number, how many members and answers, when the group was made and last
used. Names and answers can't be read. People can tell you the number of their group from their settings. A deleted group is kept for 90 days in `deleted/` beside the database,
and can be brought back from the page. Its phones keep their answers; after it is brought back they go on by themselves.
Everything about it is at `/admin`, `/admin.js` and `/admin/api`, so a reverse proxy can keep `/admin*` to your own network.

**A message to everyone** is written there too, in Danish, English or both. It comes with the next synchronisation and is shown
until the person taps OK. There is one at a time, kept in `message.json` beside the database. It doesn't reach those who no longer open the app.

### New names

Put a new `data/` in place and restart the server; the phones fetch it by themselves. Answers belong to the name, not
to a place in a list: new names simply come up, and filters on popularity follow the new numbers.
Names no longer approved stop coming up, but answers to them are kept (ones you liked are listed) and count
again if the name returns.

### New versions of the app: rules that keep answers safe

- The app was first called Fællesnavn. `faellesnavn` is still its name in the phone's database, the backup file and
  the server's file, because changing it there would lose answers.
- The server's database, the phone's database, the messages and the backup file each have a version number.
  **Never change what a number means; add a new one, and a step from the old one.** Steps are never removed.
- The server copies its database to `<file>.version-N-<time>` before upgrading, upgrades in one go or
  not at all, and refuses a database from a newer version. Copies with readable
  groups (versions 0 and 1) are deleted after 30 days, when all groups are encrypted; the rest can be deleted by hand. The same goes for readable groups in `deleted/`.
- A new server must understand the messages of released apps (`OLDEST` in `server.py`). If that can't be
  done, it answers `update`: the phone keeps the answers and sends them after updating.
- An older app ignores kinds of filter it doesn't know.
- `tests/old/` holds data exactly as earlier versions wrote it, and the tests load it. Add to it with every new format.

## The Android app

`android/` is a thin shell in Kotlin, without libraries, around the same pages. They are packed into the app together with the names
(`tools/pack.py`), so no code ever comes from the server: it can't be swapped there, and the app opens without a connection. The
differences are all in `web/place.js`: the server is chosen at the start, or comes with an invitation link, and the login is a token
instead of a cookie. What a browser would have done, such as saving and sharing, the app does (`MainActivity.kt`).

`android/build.sh navnefinder.apk https://your.server` builds a test version in a container. It is called "Navnefinder test" and
installs beside a real one. The key it is signed with is made the first time, in `~/.config/navnefinder`; phones only take updates
signed with the same key. Building means accepting Google's terms for the Android SDK.

- `https` is needed, also at home.
- Phones get new versions of the app later than the web does. A server must go on understanding the app's protocol (`OLDEST` in
  `server.py`) until they have.

## Privacy

`/privacy` tells this to the users, in Danish and English (`web/privacy.html`). **Change it together with what the server keeps**,
and read it through for your own server: you are the one responsible for the data on it.

There are no accounts, emails, trackers or third-party requests. Names, answers, rules and devices are encrypted on the phones
(AES-256-GCM, with a random key for each group). The key travels in the part of an invitation after the `#`, which browsers
don't send. The server sees how many members, devices and answers there are, and when things were used.
**[docs/access.md](docs/access.md) has all of it:** who can do what, invitations, devices, the recovery code, and what this doesn't protect against.
The main limit is that the server hands out the app, so its users still have to trust that it is the real one.

"Hidden until you have answered" is only kept by the app, as everybody's answers are on everybody's phone.

Groups from before the encryption (database version 1) are encrypted by the phone of whoever is in charge, the next time it opens the
app. The others then need a new link each; until then their answers wait on their phones.

## Data

`tools/build_names.py` builds the first two files in a few hours, because births can only be looked
up one name at a time. `tools/build_origins.py` then builds the third. Both can be interrupted.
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
  from where the name itself comes from. Danes count as four times better known.
- Names given to at least 100 babies link to [Dansk Navneleksikon](https://ordnet.dk/dnl/), whose texts may not be copied.

Wikipedia allows about ten questions a minute from tools that don't say who runs them, so a rebuild takes a few hours.

## Development

`server.py` is the whole backend. In `web/`, `logic.js` is what the app knows (filters, orders, lists; plain
functions without a page), `crypto.js` encrypts, `store.js` keeps and synchronises, `qr.js` makes QR codes, `app.js` draws. No dependencies and no build step.

    python3 -m unittest discover -s tests
    for t in logic sync swipe filters search install admin people; do uv run -q --no-project --with playwright python tests/browser/$t.py; done

The browser tests need Chrome (or `playwright install chromium` and `CHANNEL=chromium`). They print `ok` and
`FAIL` lines and a list of `ERRORS`, and set no exit code.

Ideas for later: members suggesting filters to the one who sets them, similar spellings shown together, more name lists than the Danish one.

## Licence

The code is free software under the [GNU AGPL](LICENSE), version 3 or later. You may use, change, share and sell it. If you let others use
a version you have changed, also just over the network, they must be able to get its code: set `SOURCE_URL` to where it is.

The data belongs to its sources and has terms of its own: [data/LICENSE.md](data/LICENSE.md).
