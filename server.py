#!/usr/bin/env python3
# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""Navnefinder: find a baby name together. Python standard library and SQLite, nothing else.

The phones do the work: they hold the names and everyone's answers, and pick the cards. The server
hands out the files, keeps a log of the answers and passes them on (POST /api/sync). What is in
the answers, the nicknames and the group's choices is sealed on the phones (web/crypto.js): the
server never gets the key, so it can count them but not read them.
"""
import functools
import gzip
import hashlib
import hmac
import html
import ipaddress
import json
import logging
import os
import pathlib
import re
import secrets
import shutil
import socket
import sqlite3
import threading
import time
import unicodedata
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
log = logging.getLogger("navnefinder")


def setting(name, default=""):
    """A setting from the environment, as text. An empty one is the same as none."""
    return os.environ.get(name, "").strip() or default


def number(name, default):
    value = setting(name, str(default))
    if not re.fullmatch("[0-9]{1,9}", value):
        raise SystemExit(f"{name} must be a whole number, 0 or more, not {value!r}")
    return int(value)


def switch(name):
    """Off unless it is turned on. Anything else stops the server, so that nothing is left open by a slip."""
    value = setting(name, "off").lower()
    if value not in ("on", "true", "yes", "1", "off", "false", "no", "0"):
        raise SystemExit(f"{name} must be on or off, not {value!r}")
    return value in ("on", "true", "yes", "1")


# Where the code of this very version can be had: the licence promises it to everyone who uses the app.
SOURCE = setting("SOURCE_URL", "https://github.com/tueboesen/navnefinder")
COOKIE = "navnefinder_session"
# The pages in the Android app come from here, an address no website can have. Only the app may call from another
# address than our own. It sends its session itself: never a cookie, so that nothing is done in a browser's name.
APP = "https://appassets.androidplatform.net"
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L
# What lets a phone in, and for how long it can be used. Each works once, except the recovery code.
INVITATIONS = {"join": 7 * 86400, "device": 15 * 60, "recovery": None}
# Protocol: raise PROTOCOL when the messages change, and keep answering older apps, back to
# OLDEST. An app older than that is told to update itself; its answers wait on the phone.
PROTOCOL = OLDEST = 3

MAX_MEMBERS = 10
MAX_SESSIONS = 20  # phones and browsers per member
MAX_BODY = 256 * 1024
MAX_FILTERS = 160 * 1024  # characters of sealed filters in a group
MAX_SEALED = 500  # characters in anything else that is sealed
MAX_ANSWERS = 500  # in one request
MAX_CHANGES = 2000  # in one reply
MAX_LOG = 60_000  # answers in a group, more than there are names. That is 13 MB
MAX_DB = number("MAX_DATABASE_MB", 500) * 1024 ** 2  # no new groups when the database is this large
UNUSED = 366 * 86400  # a group nobody opens for 12 months is deleted. web/app.js and privacy.html say so
START = 30 * 86400  # how long a start code from the administrator can be used
SIGNUP = 7 * 86400  # and one that somebody took a free place with
MAX_SIGNUPS = 3  # free places for one address in a day
MAX_PLACES = 100_000
TRAFFIC_DAYS = 400  # how long the sums of a day are kept
MAX_MESSAGE = 500  # characters in the administrator's message, per language
COPIES = 30 * 86400  # how long the copy of the database from before an upgrade is kept
REGRET = 90 * 86400  # how long a group deleted by the administrator can be brought back





STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/logic.js": ("logic.js", "text/javascript; charset=utf-8"),
    "/look.js": ("look.js", "text/javascript; charset=utf-8"),
    "/crypto.js": ("crypto.js", "text/javascript; charset=utf-8"),
    "/place.js": ("place.js", "text/javascript; charset=utf-8"),
    "/qr.js": ("qr.js", "text/javascript; charset=utf-8"),
    "/store.js": ("store.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/.well-known/assetlinks.json": ("assetlinks.json", "application/json"),  # Android opens our links in the app
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/icon-180.png": ("icon-180.png", "image/png"),
    "/icon-192.png": ("icon-192.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
}
ADMIN = {  # only there when an admin password is set. Everything about it is below /admin
    "/admin": ("admin.html", "text/html; charset=utf-8"),
    "/admin.js": ("admin.js", "text/javascript; charset=utf-8"),
}


class ApiError(Exception):
    def __init__(self, status, key):
        super().__init__(key)
        self.status, self.key = status, key


# ---------- the names ----------

def fold(text):
    """Text without accents, so that andre finds André; æ, ø and å stay letters of their own."""
    text = text.lower().translate(LOOKALIKES)
    return "".join(c for c in unicodedata.normalize("NFD", text)
                   if not unicodedata.combining(c)).translate(PLACEHOLDERS)


# å is a letter plus a ring to Unicode, so it is kept out of the way while accents are removed
LOOKALIKES = str.maketrans({"å": "\1", "ä": "æ", "ö": "ø", "ð": "d", "þ": "th"})
PLACEHOLDERS = str.maketrans({"\1": "å"})
ALPHABET = {c: chr(i + 97) for i, c in enumerate("abcdefghijklmnopqrstuvwxyzæøå")}


def alphabetical(name):
    """Sorts as in Danish: æ, ø, å last, accents only as a tie-break."""
    return "".join(ALPHABET.get(c, " ") for c in fold(name)), name



class Names:
    """The names, ready to be sent to the phones as two files: everything the filters and orders
    need, and the longer texts. version changes whenever the contents do, and then every phone
    fetches them again. Answers are kept by name, so they survive that."""

    def __init__(self, folder):
        folder = pathlib.Path(folder)

        def rows(filename):
            return (folder / filename).read_text(encoding="utf-8").splitlines()
        header, *births_rows = rows("births.tsv")
        first, latest = map(int, re.search(r"(\d{4})-(\d{4})", header).groups())
        births = {tuple(row.split("\t")[:2]): row.split("\t")[2] for row in births_rows}
        info = {entry["name"]: entry for entry in map(json.loads, rows("origins.jsonl"))}
        # where the sources don't say where a name is from: read out of their texts, or an AI's suggestion
        suggested = {name: more for name, *more in (row.split("\t") for row in rows("suggested.tsv") if row[:1] != "#")} \
            if (folder / "suggested.tsv").exists() else {}
        bearers = {entry["name"]: entry for entry in map(json.loads, rows("bearers.jsonl"))} \
            if (folder / "bearers.jsonl").exists() else {}
        living, living_years = {}, []
        if (folder / "living.tsv").exists():
            header_living, *living_rows = rows("living.tsv")
            living_years = [int(y) for y in re.findall(r"\d{4}", header_living)]
            living = {name: numbers for name, *numbers in (row.split("\t") for row in living_rows)}
        self.genders = dict(row.split("\t") for row in rows("names.tsv"))
        # the day names.tsv was last the same as the official list
        updated = (folder / "updated.txt").read_text().strip() \
            if (folder / "updated.txt").exists() else None
        lines, texts = [], []
        for name in sorted(self.genders, key=alphabetical):
            about, had, unsourced = info.get(name, {}), bearers.get(name, {}), ""
            if name in suggested and not about.get("origins"):
                origins, base, basis = suggested[name]
                about = {**about, "origins": origins.split(","), "of": about.get("of") or base}
                unsourced = "1" if basis == "ai" else ""
            figures, people = had.get("figures", []), had.get("people", [])
            lines.append("\t".join((name, self.genders[name], ",".join(about.get("origins", ())),
                                    about.get("of", ""), births.get((name, "M"), ""),
                                    births.get((name, "F"), ""),
                                    ",".join(f["theme"] for f in figures), *living.get(name, ("", "")), unsourced)))
            if about.get("text") or figures or people:
                more = [{"figures": figures, "people": people}] if figures or people else []
                texts.append(json.dumps([name, about.get("text", {}), *more], ensure_ascii=False))
        digest = hashlib.sha256("\n".join([header, updated or "", str(living_years), *lines, *texts]).encode()).hexdigest()
        self.version = digest[:12]
        head = json.dumps({"format": 1, "version": self.version, "first": first, "latest": latest,
                           "updated": updated, "living": living_years})
        self.about = {"count": len(lines), "updated": updated, "latest": latest,
                      "living": max(living_years, default=None)}  # for the administrator
        self.files = {"/data/names": _packed([head, *lines]),
                      "/data/texts": _packed([head, *texts])}


def _packed(lines):
    raw = "\n".join(lines).encode()
    return raw, gzip.compress(raw, 6, mtime=0)


def _number(value, highest):
    return value if type(value) is int and 0 <= value <= highest else None


# ---------- database ----------
#
# Each step brings the database from one version to the next (PRAGMA user_version). Never change a
# step that has been released; add one. The file is copied before any step is taken.

def _first(db):
    """groups.start is the code a group was made with, only until its phone has synchronised: then the
    code counts as used, and nothing tells any more which one it was. log.data is a sealed answer."""
    for statement in """
CREATE TABLE groups(
  code TEXT PRIMARY KEY, owner INTEGER, settings TEXT NOT NULL,
  created INTEGER NOT NULL, used INTEGER NOT NULL, start INTEGER);
CREATE TABLE members(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  group_code TEXT NOT NULL REFERENCES groups(code) ON DELETE CASCADE,
  nickname TEXT NOT NULL, settings TEXT NOT NULL DEFAULT '{}', created INTEGER NOT NULL,
  may_invite INTEGER NOT NULL DEFAULT 0, invited_by INTEGER, joined INTEGER);
CREATE INDEX members_group ON members(group_code);
CREATE TABLE sessions(
  token_hash TEXT PRIMARY KEY,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
  device TEXT, created INTEGER NOT NULL DEFAULT 0, used INTEGER NOT NULL DEFAULT 0);
CREATE INDEX sessions_member ON sessions(member_id);
CREATE TABLE invitations(
  proof_hash TEXT PRIMARY KEY,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
  kind TEXT NOT NULL, lock TEXT NOT NULL, made_by INTEGER NOT NULL,
  expires INTEGER, made_on TEXT NOT NULL,
  UNIQUE(member_id, kind));
CREATE TABLE log(
  rev INTEGER PRIMARY KEY AUTOINCREMENT,
  group_code TEXT NOT NULL REFERENCES groups(code) ON DELETE CASCADE,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
  id TEXT NOT NULL, data TEXT NOT NULL,
  UNIQUE(member_id, id));
CREATE INDEX log_group ON log(group_code, rev);
CREATE TABLE ended(token_hash TEXT PRIMARY KEY, why TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE starts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, code_hash TEXT NOT NULL UNIQUE,
  free INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
  made INTEGER NOT NULL, expires INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0);
CREATE TABLE choices(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE traffic(
  day TEXT NOT NULL, kind TEXT NOT NULL, requests INTEGER NOT NULL, received INTEGER NOT NULL,
  sent INTEGER NOT NULL, failed INTEGER NOT NULL, PRIMARY KEY(day, kind));
CREATE TABLE sizes(
  day TEXT PRIMARY KEY, bytes INTEGER NOT NULL, groups INTEGER NOT NULL,
  members INTEGER NOT NULL, answers INTEGER NOT NULL);
""".split(";"):
        db.execute(statement)


FIRST = 3  # the number of the first version there is a step for
STEPS = [_first]  # the next one brings version 3 to 4, and so on


def _version():
    return FIRST + len(STEPS) - 1


def open_db(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA secure_delete=ON")  # what is deleted is overwritten
    db.execute("PRAGMA temp_store=MEMORY")  # VACUUM needs room, and the container has no other place to write
    version = db.execute("PRAGMA user_version").fetchone()[0]
    tables = {r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if version > _version():
        raise SystemExit(f"{path} was made by a newer version of the app: not touched")
    if tables and version < FIRST:
        raise SystemExit(f"{path} was made before version 1.0 of the app: not touched")
    if version < _version():
        if tables and str(path) != ":memory:":
            copy = f"{path}.version-{version}-{time.strftime('%Y%m%d-%H%M%S')}"
            with sqlite3.connect(copy) as target:
                db.backup(target)
            target.close()
            log.info("upgrading the database; the old one is kept as %s", copy)
        db.execute("BEGIN IMMEDIATE")  # all of it or nothing
        try:
            for step in STEPS[version - FIRST + 1 if tables else 0:]:
                step(db)
            db.execute(f"PRAGMA user_version = {_version()}")
        except BaseException:
            db.rollback()
            db.close()
            raise
        db.commit()
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    return db


# ---------- application ----------

# what a group consists of, for deleting it in a way that can be undone
KEPT = {"groups": "SELECT * FROM groups WHERE code = ?",
        "members": "SELECT * FROM members WHERE group_code = ?",
        "invitations": "SELECT i.* FROM invitations i JOIN members m ON m.id = i.member_id"
                       " WHERE m.group_code = ?",
        "sessions": "SELECT s.* FROM sessions s JOIN members m ON m.id = s.member_id"
                    " WHERE m.group_code = ?",
        "log": "SELECT * FROM log WHERE group_code = ?"}


def _load(file):
    return json.loads(file.read_text(encoding="utf-8"))


# who a setting belongs to, and how many characters it may have. Each is kept as [sealed value, when
# it was chosen], and the newest wins.
SETTINGS = {"gender": ("group", MAX_SEALED), "reveal": ("owner", MAX_SEALED),
            "filters": ("owner", MAX_FILTERS),  # "owner": the group's, but only its owner may change it
            "order": ("member", MAX_SEALED), "period": ("member", MAX_SEALED)}


class App:
    def __init__(self, db_path, names, start_codes=False, places=0, admin_password=""):
        self.start_codes = start_codes  # whether starting a group takes a code. Joining one never does
        self.first_places = places  # free places until the administrator chooses a number
        self.admin_password = admin_password
        self.path = pathlib.Path(db_path)
        self.deleted = self.path.parent / "deleted"
        self.names = names
        self.lock = threading.RLock()
        self.db = open_db(db_path)
        self.hits = {}
        self.tally, self.tally_lock = {}, threading.Lock()
        self.message_file = pathlib.Path(db_path).parent / "message.json"
        self.message = self._read_message()
        self.tidy()

    def all(self, sql, *args):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def one(self, sql, *args):
        with self.lock:
            return self.db.execute(sql, args).fetchone()

    def throttle(self, client, limit=40, window=600, count=True):
        """Slows down guessing of group codes, mass creation of groups and runaway apps."""
        now = time.monotonic()
        with self.lock:
            if len(self.hits) > 10000:
                self._forget_hits(now)
            recent = [t for t in self.hits.get(client, ()) if t > now - window]
            if len(recent) >= limit:
                raise ApiError(429, "slow_down")
            if count:
                self.hits[client] = recent + [now]

    def _forget_hits(self, now):
        self.hits = {k: v for k, v in self.hits.items()
                     if v[-1] > now - (86400 if k.startswith("signup ") else 600)}

    def tidy(self):
        """Deletes what has had its time. Runs at the start and then every day."""
        now = time.monotonic()
        with self.lock, self.db:
            self._forget_hits(now)
            self.db.execute("DELETE FROM groups WHERE used < ?", (int(time.time()) - UNUSED,))
            self.db.execute("DELETE FROM ended WHERE at < ?", (int(time.time()) - UNUSED,))
            self.db.execute("DELETE FROM invitations WHERE expires < ?", (int(time.time()),))
            # free places that were used stay, as they count
            self.db.execute("DELETE FROM starts WHERE expires < ? AND NOT (free AND used)", (int(time.time()) - START,))
            self.db.execute("DELETE FROM traffic WHERE day < ?", (_day(-TRAFFIC_DAYS),))
            self.db.execute("DELETE FROM sizes WHERE day < ?", (_day(-TRAFFIC_DAYS),))
            self.db.execute(
                "INSERT OR REPLACE INTO sizes VALUES(?, ?, (SELECT count(*) FROM groups),"
                " (SELECT count(*) FROM members), (SELECT count(*) FROM log))", (_day(), self._size()))
        for file in self.path.parent.glob(f"{self.path.name}.version-*"):
            if file.stat().st_mtime < time.time() - COPIES:
                file.unlink()
                log.info("deleted the old copy %s", file.name)
        for file in self.deleted.glob("*.json"):
            if file.stat().st_mtime < time.time() - REGRET:
                file.unlink()

    def _size(self):
        return self.one("PRAGMA page_count")[0] * self.one("PRAGMA page_size")[0]

    # sums for the administrator: how much, never who

    def count(self, kind, received, sent, failed):
        with self.tally_lock:
            row = self.tally.setdefault((_day(), kind), [0, 0, 0, 0])
            for i, n in enumerate((1, received, sent, failed)):
                row[i] += n

    def write_tally(self):
        """Runs every minute."""
        with self.tally_lock:
            tally, self.tally = self.tally, {}
        with self.lock:
            self._forget_hits(time.monotonic())
        if tally:
            with self.lock, self.db:
                self.db.executemany(
                    "INSERT INTO traffic VALUES(?, ?, ?, ?, ?, ?) ON CONFLICT(day, kind) DO UPDATE SET"
                    " requests = requests + excluded.requests, received = received + excluded.received,"
                    " sent = sent + excluded.sent, failed = failed + excluded.failed",
                    [(*key, *row) for key, row in tally.items()])

    # codes for starting a group

    def places(self):
        """How many groups may be started without a code from the administrator, and how many are left.
        A place is taken by a code somebody fetched: for good when it is used, otherwise until it expires."""
        chosen = self.one("SELECT value FROM choices WHERE key = 'places'")
        total = int(chosen["value"]) if chosen else self.first_places
        used, held = self.one("SELECT coalesce(sum(used), 0), coalesce(sum(NOT used AND expires > ?), 0)"
                              " FROM starts WHERE free", int(time.time()))
        return {"total": total, "used": used, "held": held, "left": max(0, total - used - held)}

    def start_info(self):
        return {"needed": self.start_codes,
                "free": self.start_codes and self._size() <= MAX_DB and self.places()["left"] > 0}

    def _new_start(self, free, lasts, note=""):
        code = "-".join("".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) for _ in range(3))
        now = int(time.time())
        self.db.execute("INSERT INTO starts(code_hash, free, note, made, expires) VALUES(?, ?, ?, ?, ?)",
                        (_hash(_plain(code)), free, note, now, now + lasts))
        return {"code": code, "expires": now + lasts}

    def signup(self, client):
        """Takes one of the free places. Should places ever cost something, this is where it is paid."""
        with self.lock, self.db:
            if not self.start_info()["free"]:
                raise ApiError(409, "no_places")
            try:
                self.throttle(f"signup {client}", MAX_SIGNUPS, 86400)
            except ApiError:
                raise ApiError(429, "enough_codes") from None
            return self._new_start(True, SIGNUP)

    def _use_start(self, given):
        """The number of the code a group is started with. It counts as used when the group has synchronised.
        Until then the phone may never have heard that the group was made, and can try again."""
        if not isinstance(given, str) or not _plain(given):
            raise ApiError(403, "need_start")
        row = self.one("SELECT id FROM starts WHERE code_hash = ? AND NOT used AND expires > ?",
                       _hash(_plain(given)), int(time.time()))
        if not row:
            raise ApiError(403, "wrong_start")
        self.db.execute("DELETE FROM groups WHERE start = ?", (row["id"],))
        return row["id"]

    # sessions and groups

    def member(self, token):
        """The member a phone is logged in as; device is which of their phones it is."""
        row = token and self.one(
            "SELECT m.*, m.group_code AS code, s.token_hash, s.used AS seen FROM sessions s"
            " JOIN members m ON m.id = s.member_id WHERE s.token_hash = ?", _hash(token))
        if not row:
            ended = token and self.one("SELECT why FROM ended WHERE token_hash = ?", _hash(token))
            raise ApiError(401, ended["why"] if ended else "no_session")
        return row

    def _login(self, member_id, device=None):
        token, now = secrets.token_urlsafe(32), int(time.time())
        self.db.execute("INSERT INTO sessions(token_hash, member_id, device, created, used)"
                        " VALUES(?, ?, ?, ?, ?)", (_hash(token), member_id, device, now, now))
        self.db.execute("DELETE FROM sessions WHERE member_id = ? AND rowid NOT IN (SELECT rowid"
                        " FROM sessions WHERE member_id = ? ORDER BY rowid DESC LIMIT ?)",
                        (member_id, member_id, MAX_SESSIONS))
        return token

    def _end(self, why, where, *args):
        """Logs phones out, and remembers why, so that they can be told. What was made on them goes
        too: somebody else may have had the phone, and would come back with it."""
        self.db.execute("DELETE FROM invitations WHERE made_on IN (SELECT token_hash FROM sessions"
                        f" WHERE {where})", args)
        self.db.execute(f"INSERT OR REPLACE INTO ended SELECT token_hash, ?, ? FROM sessions WHERE {where}",
                        (why, int(time.time()), *args))
        self.db.execute(f"DELETE FROM sessions WHERE {where}", args)

    def _may_not_invite(self, member):
        """The links to others that somebody made stop working with their right to make them."""
        self.db.execute("DELETE FROM invitations WHERE made_by = ? AND kind = 'join'", (member,))

    def _add_member(self, code, nickname, by=None, may_invite=False, joined=None):
        if len(self._members(code)) >= MAX_MEMBERS:
            raise ApiError(409, "group_full")
        return self.db.execute(
            "INSERT INTO members(group_code, nickname, created, invited_by, may_invite, joined)"
            " VALUES(?, ?, ?, ?, ?, ?)",
            (code, nickname, int(time.time()), by, may_invite, joined)).lastrowid

    def create(self, body):
        _current(body)
        nickname, device = _sealed(body.get("nickname")), _sealed(body.get("device"))
        others = body.get("others") if isinstance(body.get("others"), list) else []
        others = [_sealed(name) for name in others]
        now = int(time.time())
        settings = _settings(body.get("settings"), ("group", "owner"), now * 1000)
        self.tidy()
        if self._size() > MAX_DB:
            raise ApiError(507, "full")
        with self.lock, self.db:
            start = self._use_start(body.get("start")) if self.start_codes else None
            code = _new_code()
            self.db.execute("INSERT INTO groups(code, settings, created, used, start)"
                            " VALUES(?, ?, ?, ?, ?)", (code, _dump(settings), now, now, start))
            member = self._add_member(code, nickname, joined=now)
            self.db.execute("UPDATE groups SET owner = ? WHERE code = ?", (member, code))
            # people of a group that goes on in this one; they get their invitations later
            return self._login(member, device), {"others": [
                self._add_member(code, name, member) for name in others]}

    def bring(self, me, body):
        """Answers of people who come along into a new group and haven't joined it yet."""
        _current(body)
        with self.lock, self.db:
            self._owner_only(me)
            waiting = {m["id"] for m in self._members(me["code"]) if not m["joined"]}
            for member in waiting:
                mine = [a[1:] for a in body.get("answers", [])[:MAX_ANSWERS]
                        if isinstance(a, list) and len(a) == 3 and a[0] == member]
                self._store({"id": member, "code": me["code"]}, mine)
        return {}

    def _owner_only(self, me):
        if self.one("SELECT owner FROM groups WHERE code = ?", me["code"])[0] != me["id"]:
            raise ApiError(403, "owner_only")

    def _other(self, me, body, joined=None):
        """Somebody else in the group."""
        member = body.get("member")
        row = type(member) is int and member != me["id"] and self.one(
            "SELECT * FROM members WHERE id = ? AND group_code = ?", member, me["code"])
        if not row or joined and not row["joined"]:
            raise ApiError(404, "unknown_member")
        return row

    def invite(self, me, body):
        """join: for somebody new, or a new one for somebody in the group. device, recovery: for
        more phones of one's own. The newest of a kind replaces the one before.

        A new link for somebody who has joined lets its user in as them, so only the owner makes
        those. Somebody who may invite can only add people, and renew what they made themselves."""
        _current(body)
        kind, proof, lock = body.get("kind"), body.get("proof"), _sealed(body.get("lock"))
        if kind not in ("join", "device", "recovery") or not _is_proof(proof):
            raise ApiError(400, "bad_invitation")
        with self.lock, self.db:
            owner = self.one("SELECT owner FROM groups WHERE code = ?", me["code"])[0] == me["id"]
            if kind != "join":
                member = me["id"]
            elif body.get("member") is not None:
                other = self._other(me, body)
                if not owner and (other["joined"] or other["invited_by"] != me["id"]
                                  or not me["may_invite"]):
                    raise ApiError(403, "owner_only")
                member = other["id"]
            else:
                if not owner and not me["may_invite"]:
                    raise ApiError(403, "owner_only")
                member = self._add_member(me["code"], _sealed(body.get("nickname")), me["id"],
                                          owner and body.get("may_invite") is True)
            lasts = INVITATIONS[kind]
            self.db.execute("INSERT OR REPLACE INTO invitations VALUES(?, ?, ?, ?, ?, ?, ?)",
                            (_hash(proof), member, kind, lock, me["id"],
                             lasts and int(time.time()) + lasts, me["token_hash"]))
        return {"member": member}

    def _invitation(self, body):
        _current(body)
        proof = body.get("proof")
        row = _is_proof(proof) and self.one(
            "SELECT i.*, m.nickname, m.group_code FROM invitations i JOIN members m"
            " ON m.id = i.member_id WHERE proof_hash = ? AND (expires IS NULL OR expires > ?)",
            _hash(proof), int(time.time()))
        if not row:
            raise ApiError(404, "bad_invitation")  # never was, used, replaced or too old: no telling
        return row

    def invitation(self, body):
        """What the phone needs to tell who is invited by whom. Doesn't use the invitation."""
        row = self._invitation(body)
        by = self.one("SELECT nickname FROM members WHERE id = ?", row["made_by"])
        return {"kind": row["kind"], "lock": row["lock"], "member": row["member_id"],
                "nickname": row["nickname"], "by": by and by["nickname"]}

    def accept(self, body):
        device = _sealed(body.get("device"))
        with self.lock, self.db:
            row = self._invitation(body)
            # A recovery code works until there is a new one: if the reply got lost, it would be gone
            if row["kind"] != "recovery":
                self.db.execute("DELETE FROM invitations WHERE proof_hash = ?", (row["proof_hash"],))
            self.db.execute("UPDATE members SET joined = coalesce(joined, ?) WHERE id = ?",
                            (int(time.time()), row["member_id"]))
            return self._login(row["member_id"], device), {}

    def change_member(self, me, body):
        """By the owner: another name, the right to invite, or handing over the group."""
        _current(body)
        with self.lock, self.db:
            self._owner_only(me)
            other = self._other(me, body, joined=body.get("owner") is True)
            if "nickname" in body:
                self.db.execute("UPDATE members SET nickname = ? WHERE id = ?",
                                (_sealed(body["nickname"]), other["id"]))
            if "may_invite" in body:
                self.db.execute("UPDATE members SET may_invite = ? WHERE id = ?",
                                (body["may_invite"] is True, other["id"]))
                if body["may_invite"] is not True:
                    self._may_not_invite(other["id"])
            if body.get("owner") is True:
                self.db.execute("UPDATE groups SET owner = ? WHERE code = ?",
                                (other["id"], me["code"]))
                self._may_not_invite(me["id"])
        return {}

    def remove(self, me, body):
        """Takes somebody out of the group, with their answers, phones and invitations. Those who
        may invite can take back what they made themselves and nobody has used."""
        _current(body)
        with self.lock, self.db:
            other = self._other(me, body)
            if other["joined"] or other["invited_by"] != me["id"]:
                self._owner_only(me)
            self._end("removed", "member_id = ?", other["id"])
            self._may_not_invite(other["id"])
            self.db.execute("DELETE FROM members WHERE id = ?", (other["id"],))
        return {}

    def log_out(self, me, body):
        """One of one's own phones, or all but this one."""
        _current(body)
        with self.lock, self.db:
            if body.get("device") == "others":
                self._end("logged_out", "member_id = ? AND token_hash <> ?", me["id"], me["token_hash"])
            else:
                self._end("logged_out", "member_id = ? AND substr(token_hash, 1, 16) = ?"
                          " AND token_hash <> ?", me["id"], str(body.get("device")), me["token_hash"])
        return {}

    # for the administrator

    def admin(self, body, client):
        """Every request carries the password. After ten wrong ones not even the right one helps
        for a while, or guessing could just go on."""
        guesses = f"admin {client}"
        self.throttle(guesses, 10, count=False)
        given = body.get("password")
        if not isinstance(given, str) or not hmac.compare_digest(
                given.strip().encode(), self.admin_password.encode()):
            self.throttle(guesses, 10)
            raise ApiError(403, "wrong_password")
        new = None
        if "start" in body:
            note = body["start"] if isinstance(body["start"], str) else ""
            with self.lock, self.db:
                new = self._new_start(False, START, " ".join(note.split())[:60])
        elif "cancel" in body:  # one that wasn't used: a number, or all the free ones
            with self.lock, self.db:
                self.db.execute("DELETE FROM starts WHERE NOT used AND "
                                + ("free" if body["cancel"] == "free" else "NOT free AND id = ?"),
                                () if body["cancel"] == "free" else (_number(body["cancel"], 2**60),))
        elif "places" in body:
            if _number(body["places"], MAX_PLACES) is None:
                raise ApiError(400, "bad_number")
            with self.lock, self.db:
                self.db.execute("INSERT OR REPLACE INTO choices VALUES('places', ?)", (str(body["places"]),))
            log.info("the administrator set the free places to %d", body["places"])
        elif "delete" in body:
            self._delete_group(body["delete"])
        elif "restore" in body:
            self._restore_group(body["restore"])
        elif "forget" in body:
            self._deleted_file(body["forget"]).unlink()
            log.info("the administrator deleted a group for good")
        elif "message" in body:
            self._set_message(body["message"])
        self.tidy()
        self.write_tally()
        with self.lock:
            answers = dict(self.all("SELECT member_id, count(*) FROM log GROUP BY 1"))
            sizes = dict(self.all("SELECT group_code, sum(length(data) + length(id)) FROM log GROUP BY 1"))
            groups = [{"code": g["code"], "bytes": sizes.get(g["code"], 0) + len(g["settings"]),
                       "created": g["created"], "used": g["used"],
                       "answers": [answers.get(m["id"], 0) for m in self._members(g["code"])]}
                      for g in self.all("SELECT * FROM groups ORDER BY used DESC, created DESC")]
            starts = [dict(r) for r in self.all(
                "SELECT id, note, made, expires, used FROM starts WHERE NOT free ORDER BY id DESC LIMIT 200")]
            traffic = [list(r) for r in self.all("SELECT * FROM traffic WHERE day > ? ORDER BY day, kind", _day(-90))]
            history = [list(r) for r in self.all("SELECT * FROM sizes WHERE day > ? ORDER BY day", _day(-90))]
        copies = [*self.path.parent.glob(f"{self.path.name}.version-*"), *self.deleted.glob("*.json")]
        return {"today": _day(), "new_start": new, "starts": starts, "start_codes": self.start_codes,
                "places": self.places(), "traffic": traffic, "sizes": history,
                "copies": sum(f.stat().st_size for f in copies), "most": MAX_DB,
                "disk": shutil.disk_usage(self.path.parent).free,
                "groups": groups, "bytes": self._size(), "names": self.names.about,
                "deleted": [{"id": f.stem, "at": int(f.stat().st_mtime), **_summary(_load(f))}
                            for f in sorted(self.deleted.glob("*.json"), reverse=True)],
                "days": REGRET // 86400, "message": self.message}

    def _read_message(self):
        try:
            return _load(self.message_file)
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            log.exception("the message to everyone can't be read")
            return None

    def _set_message(self, value):
        """What every phone shows until it is tapped away: {"da": ..., "en": ...}, None for nothing.
        There is one at a time. It is a file of its own, as it belongs to no group."""
        with self.lock:
            if value is None:
                self.message_file.unlink(missing_ok=True)
                self.message = None
                return
            value = value if isinstance(value, dict) else {}
            texts = {key: value[key].strip() for key in ("da", "en")
                     if isinstance(value.get(key), str) and value[key].strip()}
            if not texts or max(map(len, texts.values())) > MAX_MESSAGE:
                raise ApiError(400, "bad_message")
            message = {"id": secrets.token_hex(6), "at": int(time.time()), **texts}
            part = self.message_file.with_suffix(".part")
            part.write_text(_dump(message), encoding="utf-8")
            part.replace(self.message_file)
            self.message = message
        log.info("the administrator wrote a message to everyone")

    def _delete_group(self, key):
        """Into a file first. The phones keep their answers, and can start a new group with them."""
        with self.lock, self.db:
            code = key if isinstance(key, str) else ""
            if not self.one("SELECT 1 FROM groups WHERE code = ?", code):
                raise ApiError(404, "unknown_group")
            kept = {"version": _version()} | {table: [dict(r) for r in self.all(sql, code)]
                                              for table, sql in KEPT.items()}
            self.deleted.mkdir(mode=0o700, exist_ok=True)
            name = f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}"
            part = self.deleted / f"{name}.part"
            with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w",
                      encoding="utf-8") as file:
                file.write(_dump(kept))
                file.flush()
                os.fsync(file.fileno())
            part.rename(self.deleted / f"{name}.json")
            self.db.execute("DELETE FROM groups WHERE code = ?", (code,))
        log.info("the administrator deleted a group; it is kept as %s.json", name)

    def _deleted_file(self, name):
        file = next((f for f in self.deleted.glob("*.json") if f.stem == name), None)
        if not file:
            raise ApiError(404, "unknown_group")
        return file

    def _restore_group(self, name):
        file = self._deleted_file(name)
        kept = _load(file)
        if kept["version"] != _version():
            raise ApiError(409, "other_version")
        with self.lock, self.db:
            self.db.execute("PRAGMA defer_foreign_keys = ON")
            for table in KEPT:  # numbers are never used twice, so they are still free
                for row in kept.get(table, ()):
                    self.db.execute(f"INSERT INTO {table}({', '.join(row)})"
                                    f" VALUES({', '.join('?' * len(row))})", tuple(row.values()))
            self.db.execute("UPDATE groups SET used = ? WHERE code = ?",
                            (int(time.time()), kept["groups"][0]["code"]))
        file.unlink()
        log.info("the administrator brought back %s", file.name)

    def _members(self, code):
        return self.all("SELECT * FROM members WHERE group_code = ? ORDER BY id", code)

    def leave(self, me, body):
        """Deletes the member and their answers, and the group with its last member. An owner says
        who takes over; otherwise it is whoever has been in the group longest."""
        with self.lock, self.db:
            heir = body.get("owner")
            self._end("removed", "member_id = ?", me["id"])
            self._may_not_invite(me["id"])
            self.db.execute("DELETE FROM members WHERE id = ?", (me["id"],))
            left = sorted((m["joined"], m["id"]) for m in self._members(me["code"]) if m["joined"])
            if not left:
                self.db.execute("DELETE FROM groups WHERE code = ?", (me["code"],))
            else:
                heir = heir if heir in [m for _, m in left] else left[0][1]
                self.db.execute("UPDATE groups SET owner = ? WHERE code = ? AND owner = ?",
                                (heir, me["code"], me["id"]))

    def state(self, me):
        group = self.one("SELECT * FROM groups WHERE code = ?", me["code"])
        now = int(time.time())
        waiting = {(i["member_id"], i["kind"]): i for i in self.all(
            "SELECT i.* FROM invitations i JOIN members m ON m.id = i.member_id"
            " WHERE m.group_code = ? AND (expires IS NULL OR expires > ?)", me["code"], now)}
        return {"code": group["code"], "owner": group["owner"],
                "settings": json.loads(group["settings"]),
                "members": [{"id": m["id"], "nickname": m["nickname"],
                             "settings": json.loads(m["settings"]), "joined": m["joined"],
                             "may_invite": bool(m["may_invite"]), "invited_by": m["invited_by"],
                             "until": waiting[m["id"], "join"]["expires"]
                             if (m["id"], "join") in waiting else None}
                            for m in self._members(me["code"])],
                # only about oneself
                "recovery": (me["id"], "recovery") in waiting,
                "devices": [{"id": d["token_hash"][:16], "device": d["device"], "created": d["created"],
                             "used": d["used"], "this": d["token_hash"] == me["token_hash"]}
                            for d in self.all("SELECT * FROM sessions WHERE member_id = ? ORDER BY rowid",
                                              me["id"])]}

    # synchronising

    def sync(self, me, body):
        """Takes what a phone has made since last time, and returns what it hasn't seen.

        in   v        protocol version
             since, last   how far the phone got: the rev and the id of the last answer it was sent
             state    the digest of the group's state it has
             answers  [[id, sealed [name, vote, at in ms]], ...]: may be sent twice, the id tells
             set      {setting: [sealed value, at], ...}
             device   sealed, what this phone is, when that has changed
        out  rev, last, more   where to go on from, and whether to do so at once
             reset    the server doesn't know that place, because it lost data: the phone starts
                      over and sends all its own answers again
             changes  [[id, member, sealed answer], ...]
             state, digest   the group, its settings and members, and one's own phones, if changed
             data     version of the names; now: the time here
             message  from the administrator to everyone: {id, at, da, en}, one language may be
                      missing; null when there is none
        """
        _current(body)
        self.throttle(f"sync {me['id']}", 300, 60)
        now = int(time.time() * 1000)
        with self.lock, self.db:
            sent = self._store(me, body.get("answers"))
            self._set(me, body.get("set"), now)
            if _is_sealed(body.get("device")):
                self.db.execute("UPDATE sessions SET device = ? WHERE token_hash = ?",
                                (body["device"], me["token_hash"]))
            if self.db.execute("UPDATE starts SET used = 1 WHERE id ="
                               " (SELECT start FROM groups WHERE code = ?)", (me["code"],)).rowcount:
                self.db.execute("UPDATE groups SET start = NULL WHERE code = ?", (me["code"],))
            self.db.execute("UPDATE groups SET used = ? WHERE code = ? AND used < ?",
                            (now // 1000, me["code"], now // 1000 - 86400))
            self.db.execute("UPDATE sessions SET used = ? WHERE token_hash = ? AND used < ?",
                            (now // 1000, me["token_hash"], now // 1000 - 86400))
            since = _number(body.get("since"), 2**60) or 0
            reset = since > 0 and not self.one(
                "SELECT 1 FROM log WHERE rev = ? AND id = ? AND group_code = ?",
                since, str(body.get("last")), me["code"])
            rows = self.all("SELECT * FROM log WHERE group_code = ? AND rev > ? ORDER BY rev"
                            " LIMIT ?", me["code"], 0 if reset else since, MAX_CHANGES)
            state = self.state(me)
        digest = hashlib.sha256(_dump(state).encode()).hexdigest()[:16]
        return {"v": PROTOCOL, "now": now, "data": self.names.version, "me": me["id"],
                "message": self.message,
                "reset": reset, "more": len(rows) == MAX_CHANGES,
                "rev": rows[-1]["rev"] if rows else 0 if reset else since,
                "last": rows[-1]["id"] if rows else None if reset else body.get("last"),
                "changes": [[r["id"], r["member_id"], r["data"]] for r in rows
                            if r["member_id"] != me["id"] or r["id"] not in sent],
                "digest": digest, **({} if digest == body.get("state") else {"state": state})}

    def _store(self, me, answers):
        """Adds answers to the log and returns their ids. What makes no sense is left out."""
        ids, added = set(), 0
        for item in answers[:MAX_ANSWERS] if isinstance(answers, list) else ():
            if not (isinstance(item, list) and len(item) == 2 and _is_id(item[0])
                    and _is_sealed(item[1])):
                continue
            ids.add(item[0])
            added += self.db.execute(
                "INSERT OR IGNORE INTO log(group_code, member_id, id, data) VALUES(?, ?, ?, ?)",
                (me["code"], me["id"], *item)).rowcount
        if added and self.one("SELECT count(*) FROM log WHERE group_code = ?",
                              me["code"])[0] > MAX_LOG:
            raise ApiError(507, "answers_full")  # and nothing of this request is kept
        return ids

    def _set(self, me, wanted, now):
        if not isinstance(wanted, dict) or not wanted:
            return
        group = self.one("SELECT * FROM groups WHERE code = ?", me["code"])
        stored = {"group": json.loads(group["settings"]), "member": json.loads(me["settings"])}
        whose = ("group", "member", *(["owner"] if group["owner"] == me["id"] else []))
        for key, pair in _settings(wanted, whose, now).items():
            place = stored["member" if SETTINGS[key][0] == "member" else "group"]
            if pair[1] >= place.get(key, (None, 0))[1]:
                place[key] = pair
        self.db.execute("UPDATE groups SET settings = ? WHERE code = ?",
                        (_dump(stored["group"]), me["code"]))
        self.db.execute("UPDATE members SET settings = ? WHERE id = ?",
                        (_dump(stored["member"]), me["id"]))


def _dump(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _plain(code):
    """A start code as it is compared: how it is written doesn't matter."""
    return re.sub(r"[^A-Z0-9]", "", code.upper())


def _day(offset=0):
    return time.strftime("%Y-%m-%d", time.localtime(time.time() + offset * 86400))


def _summary(kept):
    return {"code": kept["groups"][0]["code"], "members": len(kept["members"])}


def _current(body):
    if type(body.get("v")) is not int or body["v"] < OLDEST:
        raise ApiError(426, "update")


def _is_id(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[\w-]{8,40}", value, re.A))


def _is_sealed(value, most=MAX_SEALED):
    """Looks like something sealed: 12 bytes to start from, 16 to check it by, and some content."""
    return isinstance(value, str) and 40 <= len(value) <= most \
        and bool(re.fullmatch(r"[\w-]+", value, re.A))


def _sealed(value):
    if not _is_sealed(value):
        raise ApiError(400, "not_sealed")
    return value


def _settings(wanted, whose, now):
    """Those that may be set and are sealed."""
    return {key: [pair[0], min(pair[1], now)]
            for key, pair in (wanted.items() if isinstance(wanted, dict) else ())
            if key in SETTINGS and SETTINGS[key][0] in whose
            and isinstance(pair, list) and len(pair) == 2 and type(pair[1]) is int
            and _is_sealed(pair[0], SETTINGS[key][1])}


def _is_proof(value):
    """32 bytes, which only somebody with the secret of an invitation can work out."""
    return isinstance(value, str) and bool(re.fullmatch(r"[\w-]{43}", value, re.A))


def _new_code():
    """The ID of a group. It opens nothing."""
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


# ---------- HTTP ----------

# A proxy in front may keep the names for ten minutes; browsers ask each time. The app asks with the version
# it wants (?v=), so new names are never held back by it.
NAMES_CACHE = "public, max-age=0, s-maxage=600"
BUSY = ("Der er travlt lige nu. Prøv igen om lidt.\n\n"
        "Busy right now. Try again in a moment.\n").encode()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True  # or the contents wait 40 ms for the phone to confirm the headers
    timeout = 120  # longer than a proxy keeps idle connections, so it never picks a dying one
    app = None
    trust_proxy = 0
    privacy = b""

    def do_GET(self):
        self.cookie, self.received = None, 0  # connections are reused, behind a proxy even by different visitors
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return self.reply(200, {"ok": True, "app": "navnefinder", "protocol": PROTOCOL})
        static = STATIC | ADMIN if self.app.admin_password else STATIC
        if path in static:
            filename, kind = static[path]
            body = (ROOT / "web" / filename).read_bytes()
            if path == "/sw.js":
                body = body.replace(b"__BUILD__", _build().encode())
            return self.send(200, body, kind, keep=True)
        if path == "/source":
            return self.send(302, b"", "text/plain; charset=utf-8", location=SOURCE)
        if path == "/privacy":
            return self.send(200, self.privacy, "text/html; charset=utf-8", keep=True)
        if path in self.app.names.files:
            raw, packed = self.app.names.files[path]
            return self.send(200, raw, "text/plain; charset=utf-8", packed=packed, cache=NAMES_CACHE)
        self.reply(404, {"error": "not_found"})

    do_HEAD = do_GET

    def do_OPTIONS(self):
        """The browser asks whether the app may call."""
        self.cookie, self.received = None, 0
        self.send(204, b"", "text/plain") if self.shared() else self.reply(404, {"error": "not_found"})

    def do_POST(self):
        self.cookie, self.received = None, 0
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        path = self.path.split("?", 1)[0]
        if not 0 <= length <= MAX_BODY:
            self.close_connection = True
            return self.reply(413, {"error": "bad_length"})
        raw = self.rfile.read(length)
        self.received = len(raw)
        # Other sites can't send this content type without a CORS preflight, which only the app gets through.
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "json_only"})
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict):
            return self.reply(400, {"error": "bad_json"})
        app = self.app
        self.api({
            "/api/create": lambda: self.start_session(app.create, body),
            "/api/places": app.start_info,
            "/api/signup": lambda: (app.throttle(self.client()), app.signup(self.client()))[1],
            "/api/invitation": lambda: (app.throttle(self.client()), app.invitation(body))[1],
            "/api/accept": lambda: self.start_session(app.accept, body),
            "/api/invite": lambda: self.as_member(app.invite, body),
            "/api/member": lambda: self.as_member(app.change_member, body),
            "/api/bring": lambda: self.as_member(app.bring, body),
            "/api/logout": lambda: self.as_member(app.log_out, body),
            "/api/remove": lambda: self.as_member(app.remove, body),
            "/api/leave": lambda: (self.as_member(app.leave, body), self.set_cookie("", 0), {})[2],
            "/api/sync": lambda: self.as_member(app.sync, body),
            **({"/admin/api": lambda: app.admin(body, self.client())} if app.admin_password else {}),
        }.get(path))

    def api(self, action):
        if not action:
            return self.reply(404, {"error": "not_found"})
        try:
            status, data = 200, action()
        except ApiError as e:
            status, data = e.status, {"error": e.key}
        except Exception:
            log.exception("%s %s failed", self.command, self.path.split("?", 1)[0])
            status, data = 500, {"error": "server"}
        self.reply(status, data)

    def from_app(self):
        return self.headers.get("Origin") == APP

    def shared(self):
        return self.path.split("?", 1)[0].startswith(("/api/", "/data/", "/health"))

    def token(self):
        if self.from_app():
            kind, _, token = self.headers.get("Authorization", "").partition(" ")
            return token if kind == "Bearer" else None
        try:
            morsel = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
        except CookieError:
            return None
        return morsel.value if morsel else None

    def me(self):
        return self.app.member(self.token())

    def as_member(self, action, body):
        """In one go, so that nobody is removed between the check and the action."""
        with self.app.lock:
            me = self.me()
            # another tab of the browser has gone to another group, and this one doesn't know yet
            if body.get("me") not in (None, me["id"]):
                raise ApiError(409, "other_session")
            return action(me, body)

    def start_session(self, action, body):
        self.app.throttle(self.client())
        token, more = action(body)
        me = {"me": self.app.member(token)["id"], **more}
        if self.from_app():
            return {**me, "token": token}
        self.set_cookie(token, 400 * 24 * 3600)
        return me

    def set_cookie(self, value, age):
        if self.from_app():
            return
        https = self.trust_proxy and self.headers.get("X-Forwarded-Proto") == "https"
        self.cookie = (f"{COOKIE}={value}; Path=/; Max-Age={age}; HttpOnly; SameSite=Lax"
                       + ("; Secure" if https else ""))

    def client(self):
        """Who to slow down. Each proxy of ours adds one address at the end of X-Forwarded-For;
        what stands before those was sent by the visitor and may be made up."""
        address = self.client_address[0]
        if self.trust_proxy:
            chain = ",".join(self.headers.get_all("X-Forwarded-For", [])).split(",")
            address = chain[-self.trust_proxy:][0].strip() or address
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return address
        # one home has a whole /64 of IPv6 addresses
        return str(ip) if ip.version == 4 else str(ipaddress.ip_network((ip, 64), strict=False))

    def reply(self, status, data):
        self.send(status, json.dumps(data, ensure_ascii=False).encode(),
                  "application/json; charset=utf-8", self.cookie)

    def send(self, status, body, kind, cookie=None, packed=None, location=None, keep=False, cache=None):
        """keep: the same for everyone, so it is only compressed once."""
        zipped = "gzip" in self.headers.get("Accept-Encoding", "") and len(body) > 1000 \
            and not kind.startswith("image/png")
        if zipped:
            body = packed or (_zipped(body) if keep else gzip.compress(body, 6))
        if self.server.crowded():
            self.close_connection = True  # makes room for the next one
        self.send_response(status)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Vary", "Accept-Encoding")
        if zipped:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Cache-Control", cache or ("no-store" if "json;" in kind else "no-cache"))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        if self.shared():
            self.send_header("Access-Control-Allow-Origin", APP)
            if self.command == "OPTIONS":
                self.send_header("Access-Control-Allow-Methods", "GET, POST")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
                self.send_header("Access-Control-Max-Age", "86400")
        if location:
            self.send_header("Location", location)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        content = body if self.command != "HEAD" else b""
        kind = self.kind()
        if kind:
            self.app.count(kind, self.received, len(content), status >= 500)
        self.wfile.write(content)

    def kind(self):
        """What a request counts as. The container's own checks of /health aren't traffic."""
        path = self.path.split("?", 1)[0]
        return None if path == "/health" else "sync" if path == "/api/sync" else "names" if path.startswith("/data/") \
            else "admin" if path.startswith("/admin") else "groups" if path.startswith("/api/") \
            else "pages" if path in STATIC or path in ("/privacy", "/source") else "other"

    def log_message(self, fmt, *args):
        log.debug(fmt, *args)


@functools.lru_cache(64)
def _zipped(body):
    return gzip.compress(body, 6, mtime=0)


def _build():
    """Changes whenever a file of the app does; tells the phones there is a new version."""
    return hashlib.sha256(b"".join((ROOT / "web" / f).read_bytes()
                                   for f, _ in STATIC.values())).hexdigest()[:12]


def privacy_page(contact="", notes_da="", notes_en=""):
    """The page about privacy, with who runs this server and what is special about it."""
    page = (ROOT / "web" / "privacy.html").read_text(encoding="utf-8")
    for key, text, otherwise in (
            ("CONTACT_DA", contact, "Den, der driver denne server, har ikke skrevet, hvordan man får fat i vedkommende."),
            ("CONTACT_EN", contact, "Whoever runs this server hasn't said how to reach them."),
            ("NOTES_DA", notes_da, ""), ("NOTES_EN", notes_en, "")):
        page = page.replace(f"<!--{key}-->", html.escape(text or otherwise))
    return page.encode()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    tidied = written = 0
    request_queue_size = 128
    most = 250  # connections at once, each with a thread of its own

    def __init__(self, *args):
        self.open, self.counting = 0, threading.Lock()
        super().__init__(*args)

    def crowded(self):
        """Nearly full: connections are closed after the answer, rather than kept for the next request."""
        return self.open > self.most * 0.8

    def process_request(self, request, client_address):
        with self.counting:
            full = self.open >= self.most
            self.open += not full
        if full:
            return self.turn_away(request)
        try:
            super().process_request(request, client_address)
        except RuntimeError:  # the system has no more threads
            with self.counting:
                self.open -= 1
            self.turn_away(request)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self.counting:
                self.open -= 1

    def turn_away(self, request):
        """Says so at once, in this thread, so it mustn't wait for a slow visitor. The app tries again by itself."""
        try:
            request.settimeout(0.05)
            asked = request.recv(65536)
            healthy = asked.startswith(b"GET /health ")  # being busy isn't being ill
            body = b'{"ok": true, "app": "navnefinder"}' if healthy else BUSY
            request.sendall(b"HTTP/1.1 %s\r\nContent-Type: %s; charset=utf-8\r\nContent-Length: %d\r\n"
                            b"Cache-Control: no-store\r\nRetry-After: 20\r\nConnection: close\r\n\r\n%s"
                            % (b"200 OK" if healthy else b"503 Service Unavailable",
                               b"application/json" if healthy else b"text/plain", len(body), body))
            request.shutdown(socket.SHUT_WR)
        except OSError:
            pass
        finally:
            request.close()

    def service_actions(self):  # called about twice a second
        if time.monotonic() - self.written > 60:
            self.written = time.monotonic()
            try:
                self.RequestHandlerClass.app.write_tally()
            except Exception:
                log.exception("could not write down the traffic")
        if time.monotonic() - self.tidied < 86400:
            return
        self.tidied = time.monotonic()
        try:
            self.RequestHandlerClass.app.tidy()
        except Exception:
            log.exception("could not delete what is old; trying again tomorrow")


def make_server(db_path, names, host="127.0.0.1", port=8080, trust_proxy=0,
                start_codes=False, places=0, admin_password="", privacy=()):
    handler = type("BoundHandler", (Handler,),
                   {"app": App(db_path, names, start_codes, places, admin_password),
                    "trust_proxy": trust_proxy, "privacy": privacy_page(*privacy)})
    server = Server((host, port), handler)
    server.tidied = time.monotonic()  # the app did it just now
    return server


def main():
    level = setting("LOG_LEVEL", "INFO").upper()
    if level not in ("DEBUG", "INFO", "WARNING", "ERROR"):
        raise SystemExit(f"LOG_LEVEL must be DEBUG, INFO, WARNING or ERROR, not {level!r}")
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(message)s")
    start_codes, places, password = switch("START_CODES"), number("FREE_PLACES", 0), setting("ADMIN_PASSWORD")
    names = Names(setting("DATA_DIR", ROOT / "data"))
    db_path = pathlib.Path(setting("DB_PATH", ROOT / "state" / "navnefinder.db"))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    host, port = setting("HOST", "127.0.0.1"), number("PORT", 8080)
    server = make_server(db_path, names, host, port,
                         number("PROXY_COUNT", 0), start_codes, places, password,
                         [setting(key) for key in ("PRIVACY_CONTACT", "PRIVACY_NOTES_DA", "PRIVACY_NOTES_EN")])
    if start_codes and not password and not server.RequestHandlerClass.app.places()["total"]:
        log.warning("START_CODES is on, but without ADMIN_PASSWORD or FREE_PLACES nobody can get a code")
    log.info("%d names loaded, listening on http://%s:%d", len(names.genders), host, port)
    server.serve_forever()


if __name__ == "__main__":
    main()
