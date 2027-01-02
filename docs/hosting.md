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

- `PROXY_COUNT: "1"`, now that there is a proxy in front, so the server can tell its visitors apart.
- `PRIVACY_CONTACT`: who you are and how to reach you, if others than yourself will use it.
- `START_CODES: "on"` and an `ADMIN_PASSWORD`, if not everyone who finds the address should be able to start a group.

Also change `"8080:8080"` under `ports` to `"127.0.0.1:8080:8080"` if the proxy is on the same computer. Then nobody can go around it.

**4. Start it again with the new settings.** Do this each time you change one. Groups and answers are kept:

    docker compose up -d --build

**5. Open your own address** on your phone and start a group.

**Without Docker:** `python3 server.py` starts the same server on <http://127.0.0.1:8080>. It needs only Python 3.10 or newer. The settings are then environment
variables, such as `PROXY_COUNT=1 python3 server.py`, and you must see to it yourself that it starts with the computer.

## What goes where

The `navnefinder` folder has the program, and nothing in it changes while the server runs:

| | |
|---|---|
| `server.py` | the whole server |
| `web/` | the app, as the browser gets it |
| `data/` | the names, with numbers and texts about them |
| `compose.yml` | your settings |
| `Dockerfile` | how the Docker image is built |
| `android/`, `tools/`, `tests/`, `docs/`, `fastlane/` | the Android app, the scripts that build `data/`, tests, guides and texts for app stores. The server doesn't use them |

What the server writes is in a folder of its own, the *state folder*. With Docker it is a volume called `navnefinder_state`, which the server sees as `/state`.
Without Docker it is `state/`:

| | |
|---|---|
| `navnefinder.db` | the database: all groups and answers, start codes and the daily sums. While the server runs, there are also two files ending in `-wal` and `-shm`, which belong to it |
| `navnefinder.db.version-…` | a copy from before a new version changed the database. It is deleted after 30 days |
| `deleted/` | groups deleted on `/admin`, kept for 90 days |
| `message.json` | the message to everyone, if there is one |

On the way to a phone, a request goes through your proxy, which has the certificate, to `server.py` on port 8080. The server reads the names from `data/` when it
starts, and the groups from the database.

## Settings

Each setting is a line under `environment` in your `compose.yml`, such as `START_CODES: "on"`. Keep the quotation marks. A setting that is empty or left
out gets its default. If a value can't be used, the server doesn't start, and its log tells why: `docker compose logs`.

### Who can start a group

| Setting | Values | Default | |
|---|---|---|---|
| `START_CODES` | `on` or `off` | `off` | `off`: anyone who finds your server can start a group. `on`: it takes a start code, which works for one group. Joining a group always takes an invitation from it, whatever you choose |
| `ADMIN_PASSWORD` | a password | empty | The password for `/admin`, where you make start codes and [look after the server](#administration). Empty: there is no such page. Choose a long one. Ten wrong guesses close the page for ten minutes |
| `FREE_PLACES` | a number | `0` | How many start codes people can fetch themselves, one for each group. `0`: only you can hand out codes. It is only used when `START_CODES` is `on`, and only until you choose a number on `/admin` |

### What your users are told

| Setting | Values | Default | |
|---|---|---|---|
| `PRIVACY_CONTACT` | text | empty | Who runs the server and how to reach them, shown on `/privacy`. Empty: the page says that you haven't told how to reach you, so fill it in before others use your server |
| `PRIVACY_NOTES_DA` | text in Danish | empty | What is special about your server, shown on the Danish `/privacy`: access logs, proxies, who else handles the data |
| `PRIVACY_NOTES_EN` | text in English | empty | The same for the English page |
| `SOURCE_URL` | a web address | this project on GitHub | Where the link to the source code under Settings in the app goes. Change it if you have changed the code: the licence asks you to share your version with your users |

### How the server runs

| Setting | Values | Default | |
|---|---|---|---|
| `PROXY_COUNT` | a number | `0` | How many reverse proxies a visitor passes on the way to the server. Each must add the visitor's address to `X-Forwarded-For`, as they usually do by themselves. `0`: none. `1`: for example Caddy. `2`: for example Cloudflare and then Caddy. Too low, and all visitors look like one and are slowed down together. Too high, and a visitor can pretend to be somebody else |
| `MAX_DATABASE_MB` | a number | `500` | How large the database may get, in MB, before the server stops taking new groups. Existing groups can go on as before, and people can still join them. `0`: no new groups at all |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING` or `ERROR` | `INFO` | How much is written in the log. `ERROR`: only what went wrong. `WARNING`: also what you should look at. `INFO`: also starts, upgrades and what is done on `/admin`. `DEBUG`: also every request |

### Only without Docker

The Docker image has already set these. To use another port with Docker, change the first number under `ports` instead.

| Setting | Values | Default | |
|---|---|---|---|
| `HOST` | an address | `127.0.0.1` | Who can reach the server directly. `127.0.0.1`: only programs on the same computer, such as your proxy. `0.0.0.0`: the whole network |
| `PORT` | a number | `8080` | The port it listens on |
| `DB_PATH` | a file | `state/navnefinder.db` | The database. The rest of the state folder is beside it |
| `DATA_DIR` | a folder | `data` | The names |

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
| A look for news. How often is up to each user: every minute while the app is open, or every 30 seconds with "Right away" | 0.3 kB |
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

With `ADMIN_PASSWORD` set, there is a page at `/admin`:

<img src="admin.png" width="420" alt="The overview of a server with 300 made-up groups: groups, members, traffic, storage, and a chart of the number of groups">

**Start codes** (with `START_CODES` on): a personal code, or a link with it, starts one group within 30 days. It is shown once; the
server keeps a hash. It counts as used when the new group has synchronised, so a lost reply doesn't cost it. Which group it was used for
isn't kept.

**Signup**: anyone can fetch a free code while there are places, at most 3 a day for one address. An unused one holds its place for 7 days;
a used one holds it for good. The number of places can be changed at any time, and 0 closes the signup. `App.signup` is where a payment would fit.

**Traffic and storage**: requests and bytes per day and kind, the number of groups and the size of the database, for the last 30 days. Only sums are kept
(400 days), never who. They count contents, not headers, and not what a proxy answers by itself.

**Groups**: search for a Group ID, and sort by what was last used, unused the longest, newest or largest. Each shows its ID, how many members and answers, when the group was made and last
used. Names and answers can't be read. People can find their Group ID at the bottom of their settings and tell you. A deleted group is kept for 90 days in `deleted/` beside the database,
and can be brought back from the page, or deleted for good. Its phones keep their answers; after it is brought back they go on by themselves.
Everything about it is at `/admin`, `/admin.js` and `/admin/api`, so a reverse proxy can keep `/admin*` to your own network.

**A message to everyone** is written there too, in Danish, English or both. It comes with the next synchronisation and is shown
until the person taps OK. There is one at a time, kept in `message.json` beside the database. It doesn't reach those who no longer open the app.

## New names

The names are files in `data/`, and come along when you [get a new version](#backups-and-new-versions). Often that is all that is new in it. The
phones then fetch the names from your server by themselves, so nobody has to update the Android app for it. `/admin` shows how new your names are.

Answers belong to the name, not
to a place in a list: new names simply come up, and filters on popularity follow the new numbers.
Names no longer approved stop coming up, but answers to them are kept (ones you liked are listed) and count
again if the name returns.

## Backups and new versions

To get a new version, run this in the `navnefinder` folder. Your settings, groups and answers are kept:

    git pull
    docker compose up -d --build

Everything worth keeping is in the [state folder](#what-goes-where). Before a new version changes the database, the server copies it to `<file>.version-N-<time>` beside it. It refuses
a database from a newer version, so go back to an older version of the server only together with such a copy.
