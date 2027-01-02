# Technical details

Navnefinder has three parts:

- **The server** keeps the groups and passes answers on between their phones. It is one Python file with a SQLite database.
- **The app** does everything else, on the phone: it chooses the next name, filters, finds matches and encrypts. It is plain JavaScript in the browser.
- **The Android app** is the same pages in a thin shell, written in Kotlin.

None of them uses any libraries besides what Python, the browser and Android bring along.

## Which name comes next

The phone chooses by itself, also without a connection. It leaves out the names your filters hide, those you have answered, and those
**anybody in the group has said no to**, as they can't become a match any more. What is left comes in this way:

**You share the work.** The names are divided between the members, and each begins with their own part. The division is worked out from the name
and the members alone, so all phones agree on it without talking to each other, and two people don't spend time on the same names.
When someone joins, they take a share from each of the others, and the rest stays as it was. If you finish your part, you go on with the others', from
the end they reach last.

**You choose the order of your part:**

| Order | How it works |
|---|---|
| Random | every name is equally likely to come next |
| Popular | also random, but a name given to twice as many babies in the period you choose is twice as likely to come next |
| Alphabetical | from A to Å |
| Smart | mostly names like those the group has liked, see below |

**Names the others like are mixed in,** as those are the ones that can become matches. The chance that the next name is one of them starts at 5%.
It rises by 1.5 points for each name that isn't, to at most 60%, and begins again when one has come. A name with a yes is three times as likely to be picked as one
with a maybe. The card doesn't say that somebody likes it, unless the group always shows answers. In alphabetical order
they come when it is their turn instead.

**Smart** compares what the group said yes and maybe to with what it said no to, and learns which features you like: how the name begins and ends, its
vowels, length, syllables, popularity and origin, and whether it is a double name, has accents or is for both boys and girls. Each name gets a score from that.
Some of the names are then drawn from the 100 with the best score, and the rest at random, so you aren't locked into one style. Half of the random ones are names that babies have been given. The share from the best grows
as you like more names: 40% after 8, and never more than 80%.

The numbers are at the top of `web/logic.js`.

## Synchronising

**The phone has all of it.** The names, your own answers and the others' are kept in the browser's database (IndexedDB), and the app works on those. So it
works without a connection, and an answer is always saved on the phone before it is sent.

**When it happens is up to each person,** under Settings:

| Choice | When the phone synchronises |
|---|---|
| After 10 names or 1 minute (the default) | when you have answered 10 names, or a minute has passed since last time, whichever comes first |
| Right away | shortly after each answer, and regularly while the app is open, to see if there is news |
| After a number of answers | when you have answered that many names, or changed a setting |
| At an interval, from every minute to once a day | when that much time has passed since last time |
| Only when I tap | never by itself |

Except with the last one, it also happens when you open the app, and when you leave it or close it with answers that aren't sent. For that, each answer is
encrypted as soon as it is given, so that it can be sent in the last moment. If it doesn't get through, it is sent the next time the app is opened.

Sending many answers together uses much less data than sending them one by one, as each request costs about 1 kB before it holds anything. The price is that the others
see your answers later, and you see theirs later. The default is `options` in `web/store.js`, and the other times are `EVERY` and `SOON` in the same file.

A web page can't do anything while it is closed. What was due by then happens when the app is opened again. Where the browser can tell which connection it uses, you can also choose Wi-Fi only.

**What is sent:** each time, the phone sends its new answers and changed settings and gets what is new from the others, in one request, `POST /api/sync`.
Each answer has a number of its own, so nothing is counted twice if it is sent again after a lost connection. If a name was answered twice, or a setting changed on two phones, the newest one counts.
[What the server needs](hosting.md#what-the-server-needs) tells how much data it is.

**If something is lost:**

- **The server loses data:** the phones notice and send their own answers again. If it doesn't know a phone at all any more, the answers stay on the phone,
  and come along when you use a new invitation or start a new group.
- **A phone loses its data:** everything comes back from the server when you are let in again, with another device, the recovery code, or a new link from the group's owner.

## Encryption and privacy

There are no accounts, emails, trackers or requests to others than the server. Names of people, answers, filters and kinds of device are encrypted on the phone with a key that
belongs to the group (AES-256-GCM). The key is passed on in the invitation link, in the part after the `#`, which browsers never send to a server.
So the server can't read them. It can see how many members, devices and answers a group has, and when they were used.

- **In a browser, you have to trust the server:** it also hands out the pages that encrypt. The Android app brings its pages along, and
  [anyone can check](verify.md) that it is built from this source.
- **"Hidden until you have answered" is only a courtesy of the app.** Everybody's answers are on everybody's phone.

[Access and encryption](access.md) has all of it: who can do what, invitations, devices, the recovery code, and what this doesn't protect against.
The page `/privacy` tells the users what the server keeps (`web/privacy.html`). **Change it together with what the server keeps.**

## The Android app

The app in `android/` shows the same pages as the browser. They are packed into it together with the names (`tools/pack.py`), so it opens without a connection, and
no code ever comes from the server. The differences are in `web/place.js`: which server it uses is chosen at the start or comes with an invitation link, and it
logs in with a token instead of a cookie. What a browser would have done, such as saving and sharing files, is in `MainActivity.kt`.

**Building it**

`android/build.sh navnefinder.apk https://your.server` builds a test version in a container. It is called "Navnefinder test" and
installs beside a real one. The key it is signed with is made the first time, in `~/.config/navnefinder`; phones only take updates
signed with the same key. Building means accepting Google's terms for the Android SDK. `android/verify.sh` checks that an app is built
from this source: [docs/verify.md](verify.md). If you release a version of your own, use another application ID and your own key:
`android/release-key.sh` makes one, and `android/release.sh` builds and signs with it.

- F-Droid shows the texts and pictures in `fastlane/`. `tests/browser/store_pictures.py` takes the pictures again. A new version needs
  `changelogs/<versionCode>.txt` in both languages.
- The server must have `https`, also at home.
- Invitations open in the app when they are tapped or scanned, if they lead to the server the app was built with. Android asks that server
  whether it knows the app (`web/assetlinks.json`), when the app is installed. With your own key, put its fingerprint and your application ID there.
- Phones get new versions of the app later than the web does. Until they have, a server must go on understanding them (see `OLDEST` below).

## The code

| | |
|---|---|
| `server.py` | the whole server |
| `web/app.js` | draws the pages and has all texts, in Danish and English |
| `web/logic.js` | filters, which name comes next, matches and lists. Only plain functions, which know nothing of the page |
| `web/store.js` | keeps everything on the phone and synchronises |
| `web/look.js` | the chosen design, and light or dark |
| `web/style.css` | the designs. Each is a few colours, a font and how round the corners are, at the top of the file |
| `web/crypto.js` | encrypts |
| `web/place.js` | what differs between the browser and the Android app |
| `web/sw.js` | keeps the app itself on the phone, so it opens without a connection |
| `web/qr.js` | makes QR codes |
| `web/admin.js` | the page `/admin` |
| `data/`, `tools/` | the names, and the scripts that build them: [Where the data comes from](data.md) |

There is no build step: change a file and start the server again with `python3 server.py`.

    sh tests/all.sh                            # every test
    python3 -m unittest discover -s tests      # only the server, the texts and the scripts
    python3 tests/browser/swipe.py             # one of the browser tests

The browser tests need [Playwright](https://playwright.dev/python/) and Chrome, or `playwright install chromium` and `CHANNEL=chromium`. `all.sh` tells
if anything failed. A single browser test prints `ok` and `FAIL` lines, and at last a list of `ERRORS`, which must be empty.

## New versions of the app: rules that keep answers safe

- The server's database, the phone's database, the messages and the backup file each have a version number.
  **Never change what a number means; add a new one, and a step from the old one.** Steps are never removed.
- The server copies its database to `<file>.version-N-<time>` before upgrading, upgrades in one go or
  not at all, and refuses a database from a newer version. The copies are deleted after 30 days.
- A new server must understand the messages of released apps, back to the version `OLDEST` in `server.py`. An app older than that is told to
  update: it keeps the answers and sends them afterwards.
- An older app ignores kinds of filter it doesn't know.
- `tests/old/` holds data exactly as earlier versions wrote it, and the tests load it. Add to it with every new format.
