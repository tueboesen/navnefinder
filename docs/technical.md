# Technical details

One Python file and SQLite on the server, plain JavaScript on the phones, and a thin Kotlin shell for Android. No dependencies.

## Synchronising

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

## Which name comes next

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
- **Smart** learns from the group's own answers, on the phone, which features it likes: beginning, ending,
  vowels, length, syllables, popularity and origin. A growing share of the cards, up to 80%, is
  drawn from the 100 best matches; the rest stay random so the group isn't locked into one style.

The numbers here are constants in `web/logic.js`.

## Encryption and privacy

`/privacy` tells this to the users, in Danish and English (`web/privacy.html`). **Change it together with what the server keeps**.

There are no accounts, emails, trackers or third-party requests. Names, answers, rules and devices are encrypted on the phones
(AES-256-GCM, with a random key for each group). The key travels in the part of an invitation after the `#`, which browsers
don't send. The server sees how many members, devices and answers there are, and when things were used.
**[docs/access.md](access.md) has all of it:** who can do what, invitations, devices, the recovery code, and what this doesn't protect against.
The main limit is in the browser: the server hands out the pages, so their users have to trust whoever runs it. The Android app brings its code
along, and **[docs/verify.md](verify.md) tells how anyone can check** that it is built from this source.

"Hidden until you have answered" is only kept by the app, as everybody's answers are on everybody's phone.

Groups from before the encryption (database version 1) are encrypted by the phone of whoever is in charge, the next time it opens the
app. The others then need a new link each; until then their answers wait on their phones.

## New versions of the app: rules that keep answers safe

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
signed with the same key. Building means accepting Google's terms for the Android SDK. `android/verify.sh` checks that an app is built
from this source: [docs/verify.md](verify.md). If you release a version of your own, use another application ID and your own key:
`android/release-key.sh` makes one, and `android/release.sh` builds and signs with it.

- F-Droid shows the texts and pictures in `fastlane/`. `tests/browser/store_pictures.py` takes the pictures again. A new version needs
  `changelogs/<versionCode>.txt` in both languages.
- `https` is needed, also at home.
- Phones get new versions of the app later than the web does. A server must go on understanding the app's protocol (`OLDEST` in
  `server.py`) until they have.

## Development

`server.py` is the whole backend. In `web/`, `logic.js` is what the app knows (filters, orders, lists; plain
functions without a page), `crypto.js` encrypts, `store.js` keeps and synchronises, `qr.js` makes QR codes, `app.js` draws. No dependencies and no build step.

    sh tests/all.sh                            # everything
    python3 -m unittest discover -s tests      # only the server
    python3 tests/browser/swipe.py             # one of the browser tests

The browser tests need Chrome (or `playwright install chromium` and `CHANNEL=chromium`). They print `ok` and
`FAIL` lines and a list of `ERRORS`, and set no exit code.
