# Hosting your own server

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
| `MAX_DATABASE_MB` | 500 | no new groups can be started when the database is this large. Those there are go on |
| `LOG_LEVEL` | `INFO` | |

**It needs HTTPS:** browsers only encrypt on a safe connection, or on `localhost`.
The easiest way is a reverse proxy that gets the certificate by itself, such as [Caddy](https://caddyserver.com). With a domain that points to your server, and
ports 80 and 443 open to it:

    caddy reverse-proxy --from names.example.org --to localhost:8080

Set `TRUST_PROXY` to `1` then, so the server can tell its visitors apart. Already have a proxy, such as Traefik or nginx? Send the address on to port 8080
there, with `X-Forwarded-For` and `X-Forwarded-Proto`.

## What it takes

Little: the smallest virtual server should be enough. Measured in January 2027:

| | |
|---|---|
| Memory | 75 MB in use, up to 150 MB while starting. Give it 256 MB |
| Disk | 90 MB for the Docker image, and the database: some kB at first |
| A new group | 3 kB. **Nothing is reserved:** a group grows with its answers |
| Each answer: yes, no, maybe, or a changed one | 220 bytes, and the same again for its copy if you back up |
| A couple that has answered 2,000 names between them | about 0.4 MB |
| 1,000 such groups | about 0.4 GB, so raise `MAX_DATABASE_MB` |

Answers are kept as long as the group is, also those somebody changed, as the app shows who answered what and when. When a group is deleted,
its room is used for others; the file itself doesn't get smaller.

| Sent over the network, besides about 1 kB of headers for each request | |
|---|---|
| The first time in a browser | 2.4 MB: 0.1 for the pages, 0.4 for the names, 1.9 for the texts about them. Then only what has changed |
| The first time in the Android app | nothing of that, it brings it along |
| An answer | 0.2 kB up, and 0.1 kB down to each other phone in the group |
| A look for news while the app is open, every 30 seconds unless chosen otherwise | 0.3 kB |
| Getting a whole group onto a new phone, for 2,000 answers | 0.2 MB |

An ordinary desktop computer handled 3,500 looks for news or 290 new answers a second, from one process. That is thousands of people with the app
open at once; a small computer manages a fraction of that, which is still plenty. SQLite and one process are the limit: this is made for one server, not for several sharing a database.

**If many come at once:** the server answers 250 connections at a time and tells the rest that it is busy; the app tries again by itself. Almost
everything a new visitor downloads is the names, `/data/names` and `/data/texts`. They are the same for everyone, and a proxy or CDN may keep them for ten
minutes (`s-maxage`), so let it if yours can. It must not keep anything else.

Limits: 10 members, 30 own filters, 160 KB of sealed filters per group, 60,000 answers per group (13 MB), and 500 MB of database for all groups together (`MAX_DATABASE_MB`). Groups nobody has used for 12 months are deleted (checked every day; the app and `/privacy` say so).

## Privacy is your responsibility

`/privacy` tells the users what the server keeps, in Danish and English (`web/privacy.html`). Read it through for your own server: you are the
one responsible for the data on it. Set `PRIVACY_CONTACT`, and say in `PRIVACY_NOTES_DA` and `PRIVACY_NOTES_EN` what is special about yours.
What the server can see is in [access.md](access.md).

## Administration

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

## New names

Put a new `data/` in place and restart the server; the phones fetch it by themselves. Answers belong to the name, not
to a place in a list: new names simply come up, and filters on popularity follow the new numbers.
Names no longer approved stop coming up, but answers to them are kept (ones you liked are listed) and count
again if the name returns.

## Backups and new versions

`DB_PATH` is the only state. Before a new version changes the database, the server copies it to `<file>.version-N-<time>` beside it. It refuses
a database from a newer version, so go back to an older version of the server only together with such a copy.
