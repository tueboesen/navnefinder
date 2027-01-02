# Hosting your own server

It doesn't take much to host your own version of Navnefinder. This guide gets it running on your own server, goes through the settings, and details the hardware requirements as well as your responsibilities if you decide to host it yourself.

## Getting started

You need a computer that is always on, with [Docker](https://docs.docker.com/get-docker/) and git, and a domain name that points to it.

**1. Get the code and start the server.** This downloads Navnefinder, builds it and starts it in the background:

    git clone https://github.com/tueboesen/navnefinder
    cd navnefinder
    docker compose -f compose.example.yml up -d --build

Open <http://localhost:8080> on the same computer to see that it works. It starts again by itself when the computer does.

**2. Give it HTTPS.** Answers are encrypted in the browser, and browsers only do that on a safe connection (or on `localhost`). So phones can't use the
server before it has HTTPS. The easiest way is [Caddy](https://caddyserver.com), a small program that stands in front of the server, a *reverse proxy*, and gets the
certificate by itself. Install it, let ports 80 and 443 through to your computer, and put this in its settings file, usually `/etc/caddy/Caddyfile`, with your own
domain:

    names.example.org {
        reverse_proxy localhost:8080
    }

Then run `sudo systemctl reload caddy`. Already have a proxy, such as Traefik or nginx? Send the address on to port 8080 there, with `X-Forwarded-For`
and `X-Forwarded-Proto`.

**3. Choose your settings.** Make your own copy of the example file, so new versions don't touch it:

    cp compose.example.yml compose.yml

The settings are in `compose.yml`, under `environment`. Begin with these:

- `TRUST_PROXY: "1"`, now that there is a proxy in front, so the server can tell its visitors apart.
- `PRIVACY_CONTACT`: who you are and how to reach you, if others than yourself will use it.
- `START_CODES: "1"` and an `ADMIN_PASSWORD`, if not everyone who finds the address should be able to start a group.

Also change `"8080:8080"` under `ports` to `"127.0.0.1:8080:8080"` if the proxy is on the same computer. Then nobody can go around it.

**4. Start it again with the new settings.** Do this each time you change one. Groups and answers are kept:

    docker compose up -d --build

**5. Open your own address** on your phone and start a group.

**Without Docker:** `python3 server.py` starts the same server on <http://127.0.0.1:8080>. It needs only Python 3.10 or newer. The settings are then environment
variables, such as `TRUST_PROXY=1 python3 server.py`, and you must see to it yourself that it starts with the computer.

## Settings

All of them can be left out; then the default is used. Those missing in your `compose.yml` can be added there, under `environment`.

**Who may use it**

| Setting | Default | What it does |
|---|---|---|
| `START_CODES` | off | `1`: starting a group takes a code, which you make on `/admin` or people take from the free places. Otherwise anyone can start one. Joining a group always takes an invitation from it |
| `FREE_PLACES` | `0` | how many groups may be started with a code people fetch themselves. Once you have chosen a number on `/admin`, that one counts |
| `ADMIN_PASSWORD` | none | turns on the page `/admin`, see [Administration](#administration). Choose a long one: ten wrong guesses close it for ten minutes |

**What your users are told**

| Setting | Default | What it does |
|---|---|---|
| `PRIVACY_CONTACT` | none | who runs the server and how to reach them, shown on `/privacy`. Set it before others use your server |
| `PRIVACY_NOTES_DA`, `PRIVACY_NOTES_EN` | none | what is special about your server, shown there too, in Danish and English: access logs, proxies, who else handles the data |
| `SOURCE_URL` | this project on GitHub | where the link to the source code under Settings goes. **Set it if you have changed the code:** the licence asks you to share your version with your users |

**How it runs**

| Setting | Default | What it does |
|---|---|---|
| `TRUST_PROXY` | `0` | how many reverse proxies stand in front of the server. Each must add to `X-Forwarded-For`, and the last must set `X-Forwarded-Proto` |
| `MAX_DATABASE_MB` | `500` | no new groups can be started when the database is this large. Those there are go on |
| `LOG_LEVEL` | `INFO` | how much it writes in its log: `DEBUG`, `INFO`, `WARNING` or `ERROR` |

**Only without Docker** (the Docker image has set these)

| Setting | Default | What it does |
|---|---|---|
| `HOST`, `PORT` | `127.0.0.1`, `8080` | where the server listens. `127.0.0.1` is only this computer, `0.0.0.0` is the whole network |
| `DB_PATH` | `state/faellesnavn.db` | the database, with all groups and answers. In Docker it is in the volume `state` |
| `DATA_DIR` | `data` | the folder with the names |

## What the server needs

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

To get a new version, run this in the `navnefinder` folder. Your settings, groups and answers are kept:

    git pull
    docker compose up -d --build

`DB_PATH` is the only state. Before a new version changes the database, the server copies it to `<file>.version-N-<time>` beside it. It refuses
a database from a newer version, so go back to an older version of the server only together with such a copy.
