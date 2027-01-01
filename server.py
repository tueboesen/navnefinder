#!/usr/bin/env python3
# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""Navnefinder: find a baby name together. Python standard library and SQLite, nothing else.

The phones do the work: they hold the names and everyone's answers, and pick the cards. The server
hands out the files, keeps a log of the answers and passes them on (POST /api/sync).
"""
import collections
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
import sqlite3
import threading
import time
import unicodedata
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
log = logging.getLogger("faellesnavn")

# Where the code of this very version can be had: the licence promises it to everyone who uses the app.
SOURCE = os.environ.get("SOURCE_URL", "").strip() or "https://github.com/tueboesen/navnefinder"
COOKIE = "fn_session"
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L
GENDERS = ("boy", "girl", "both")
VOTES = ("yes", "maybe", "no", None)  # None withdraws an answer
REVEAL = ("after", "always", "never")  # when members see each other's answers to a name
ORDERS = ("random", "popular", "alphabet", "smart")
PERIODS = ("year", "ten", "all")
STANDARD = ("rare", "current", "common", "short", "nordic", "double", "accents", "unisex")

# Protocol: raise PROTOCOL when the messages change, and keep answering older apps, back to
# OLDEST. An app older than that is told to update itself; its answers wait on the phone.
PROTOCOL = OLDEST = 1

MAX_MEMBERS = 10
MAX_SESSIONS = 20  # phones and browsers per member
MAX_BODY = 256 * 1024
MAX_FILTERS = 64 * 1024  # bytes of filters in a group
MAX_ANSWERS = 500  # in one request
MAX_CHANGES = 2000  # in one reply
MAX_HISTORY = 20  # answers kept per member and name, the newest
MAX_LOG = 100_000  # answers per member
MAX_DB = 2 * 1024 ** 3  # no new groups when the database is this large
UNUSED = 366 * 86400  # a group nobody opens for 12 months is deleted. web/app.js and privacy.html say so
MAX_MESSAGE = 500  # characters in the administrator's message, per language
REGRET = 90 * 86400  # how long a group deleted by the administrator can be brought back

SPANS = (1, 5, 10, 20, 1000)  # latest years a births filter can look at
MAX_NODES, MAX_DEPTH, MAX_OWN = 60, 8, 30
THEMES = ("norse", "classical", "bible", "celtic", "hindu")
ORIGINS = ("nordic", "germanic", "hebrew", "greek", "latin", "romance", "celtic", "slavic",
           "baltic", "arabic", "persian", "turkic", "indian", "eastasian", "african")

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/logic.js": ("logic.js", "text/javascript; charset=utf-8"),
    "/store.js": ("store.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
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
        bearers = {entry["name"]: entry for entry in map(json.loads, rows("bearers.jsonl"))} \
            if (folder / "bearers.jsonl").exists() else {}
        self.genders = dict(row.split("\t") for row in rows("names.tsv"))
        # names once approved: phones with an older list may still answer them
        self.removed = set(rows("removed.tsv")) if (folder / "removed.tsv").exists() else set()
        # the day names.tsv was last the same as the official list
        updated = (folder / "updated.txt").read_text().strip() \
            if (folder / "updated.txt").exists() else None
        lines, texts = [], []
        for name in sorted(self.genders, key=alphabetical):
            about, had = info.get(name, {}), bearers.get(name, {})
            figures, people = had.get("figures", []), had.get("people", [])
            lines.append("\t".join((name, self.genders[name], ",".join(about.get("origins", ())),
                                    about.get("of", ""), births.get((name, "M"), ""),
                                    births.get((name, "F"), ""),
                                    ",".join(f["theme"] for f in figures))))
            if about.get("text") or figures or people:
                more = [{"figures": figures, "people": people}] if figures or people else []
                texts.append(json.dumps([name, about.get("text", {}), *more], ensure_ascii=False))
        digest = hashlib.sha256("\n".join([header, updated or "", *lines, *texts]).encode()).hexdigest()
        self.version = digest[:12]
        head = json.dumps({"format": 1, "version": self.version, "first": first, "latest": latest,
                           "updated": updated})
        self.files = {"/data/names": _packed([head, *lines]),
                      "/data/texts": _packed([head, *texts])}

    def __contains__(self, name):
        return isinstance(name, str) and (name in self.genders or name in self.removed)


def _packed(lines):
    raw = "\n".join(lines).encode()
    return raw, gzip.compress(raw, 6, mtime=0)


# ---------- filters ----------
#
# {"standard": [the ready-made filters in use], "own": [groups]}, the same for everyone in the
# group. What they mean is in web/logic.js; here they are only checked.
#
# A group is a pair of parentheses: {"type": "group", "join", "rules": [groups and rules], "on",
# "not", "name"}. A rule is {"type": ..., "on", "not", and its values}.

def _number(value, highest):
    return value if type(value) is int and 0 <= value <= highest else None


def clean_rule(raw):
    kind = raw.get("type") if isinstance(raw, dict) else None
    if kind == "births":
        rule = {"min": _number(raw.get("min"), 10**7), "max": _number(raw.get("max"), 10**7),
                "span": raw.get("span") if raw.get("span") in SPANS else 1,
                "count": raw.get("count") if raw.get("count") in ("every", "some") else "total"}
    elif kind == "length":
        rule = {"min": _number(raw.get("min"), 99), "max": _number(raw.get("max"), 99)}
    elif kind in ("starts", "ends", "contains"):
        text = raw.get("text") if isinstance(raw.get("text"), str) else ""
        rule = {"text": ", ".join(p[:20] for p in text.lower().replace(",", " ").split()[:20])}
    elif kind == "origin":
        origins = raw.get("origins") if isinstance(raw.get("origins"), list) else []
        rule = {"origins": [o for o in ORIGINS if o in origins]}
    elif kind == "theme":
        themes = raw.get("themes") if isinstance(raw.get("themes"), list) else []
        rule = {"themes": [x for x in THEMES if x in themes]}
    elif kind in ("unisex", "accents", "double"):
        rule = {}
    else:
        return None
    return {"type": kind, "on": raw.get("on") is not False, "not": raw.get("not") is True, **rule}


def clean_group(raw, budget=None, depth=0):
    raw = raw if isinstance(raw, dict) else {}
    budget = budget or [MAX_NODES]
    rules = []
    for item in raw["rules"][:MAX_NODES] if isinstance(raw.get("rules"), list) else ():
        if budget[0] <= 0:
            break
        is_group = isinstance(item, dict) and item.get("type") == "group"
        if is_group and depth >= MAX_DEPTH:
            continue
        budget[0] -= 1
        rule = clean_group(item, budget, depth + 1) if is_group else clean_rule(item)
        if rule:
            rules.append(rule)
    name = raw.get("name")
    return {"type": "group", "on": raw.get("on") is not False, "not": raw.get("not") is True,
            "name": " ".join(name.split())[:40] if isinstance(name, str) else "",
            "join": raw.get("join") if raw.get("join") in ("any", "one") else "all",
            "rules": rules}


def clean_filters(raw):
    """Keeps only what is known and sane."""
    raw = raw if isinstance(raw, dict) else {}
    standard = raw.get("standard") if isinstance(raw.get("standard"), list) else []
    own = raw.get("own") if isinstance(raw.get("own"), list) else []
    return {"standard": [key for key in STANDARD if key in standard],
            "own": [g for g in map(clean_group, own[:MAX_OWN]) if g["rules"]]}


# ---------- database ----------
#
# Each step brings the database from one version to the next (PRAGMA user_version). Never change a
# step that has been released; add one. The file is copied before any step is taken.

def _step_1(db):
    for statement in """
CREATE TABLE groups(
  code TEXT PRIMARY KEY, owner INTEGER, settings TEXT NOT NULL,
  created INTEGER NOT NULL, used INTEGER NOT NULL);
CREATE TABLE members(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  group_code TEXT NOT NULL REFERENCES groups(code) ON DELETE CASCADE,
  nickname TEXT NOT NULL, settings TEXT NOT NULL DEFAULT '{}', created INTEGER NOT NULL);
CREATE INDEX members_group ON members(group_code);
CREATE TABLE sessions(
  token_hash TEXT PRIMARY KEY,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE);
CREATE INDEX sessions_member ON sessions(member_id);
CREATE TABLE log(
  rev INTEGER PRIMARY KEY AUTOINCREMENT,
  group_code TEXT NOT NULL REFERENCES groups(code) ON DELETE CASCADE,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
  id TEXT NOT NULL, name TEXT NOT NULL, vote TEXT, at INTEGER NOT NULL,
  UNIQUE(member_id, id));
CREATE INDEX log_group ON log(group_code, rev);
CREATE INDEX log_name ON log(member_id, name);
""".split(";"):
        db.execute(statement)


def _from_the_first_version(db):
    """The database from before the versions: answers in votes and history, filters per member."""
    old = {t: [dict(r) for r in db.execute(f"SELECT * FROM {t}")]
           for t in ("groups", "members", "sessions", "history")}
    for table in ("sessions", "votes", "history", "members", "groups"):
        db.execute(f"DROP TABLE {table}")
    _step_1(db)
    now = int(time.time())
    for g in old["groups"]:
        people = [m for m in old["members"] if m["group_code"] == g["code"]]
        if not people:
            continue
        owner = min(people, key=lambda m: m["id"])
        at = g["created"] * 1000
        settings = {"gender": [g["gender"], at], "reveal": [g.get("reveal", "after"), at],
                    "filters": [clean_filters(json.loads(owner["filters"])), at]}
        db.execute("INSERT INTO groups VALUES(?, ?, ?, ?, ?)",
                   (g["code"], owner["id"], _dump(settings), g["created"], now))
        for m in people:
            mine = json.loads(m["filters"])
            db.execute("INSERT INTO members VALUES(?, ?, ?, ?, ?)", (
                m["id"], g["code"], m["nickname"], _dump({
                    key: [mine[key], at] for key in ("order", "period")
                    if SETTINGS[key][1](mine.get(key)) is not None}), m["created"]))
    code = {m["id"]: m["group_code"] for m in old["members"]}
    db.executemany("INSERT INTO sessions VALUES(?, ?)",
                   [(s["token_hash"], s["member_id"]) for s in old["sessions"]])
    db.executemany(
        "INSERT INTO log(group_code, member_id, id, name, vote, at) VALUES(?, ?, ?, ?, ?, ?)",
        [(code[h["member_id"]], h["member_id"], f"old-{h['id']:08}", h["name"], h["vote"],
          h["at"] * 1000) for h in sorted(old["history"], key=lambda h: h["id"])])


STEPS = [_step_1]  # STEPS[n] brings version n to n + 1


def open_db(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    version = db.execute("PRAGMA user_version").fetchone()[0]
    tables = {r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if version > len(STEPS):
        raise SystemExit(f"{path} was made by a newer version of the app: not touched")
    if version < len(STEPS):
        if tables and str(path) != ":memory:":
            copy = f"{path}.version-{version}-{time.strftime('%Y%m%d-%H%M%S')}"
            with sqlite3.connect(copy) as target:
                db.backup(target)
            target.close()
            log.info("upgrading the database; the old one is kept as %s", copy)
        steps = STEPS[version:]
        if version == 0 and "votes" in tables:
            steps = [_from_the_first_version, *STEPS[1:]]
        db.execute("BEGIN IMMEDIATE")  # all of it or nothing
        try:
            for step in steps:
                step(db)
            db.execute(f"PRAGMA user_version = {len(STEPS)}")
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
        "sessions": "SELECT s.* FROM sessions s JOIN members m ON m.id = s.member_id"
                    " WHERE m.group_code = ?",
        "log": "SELECT * FROM log WHERE group_code = ?"}


def _load(file):
    return json.loads(file.read_text(encoding="utf-8"))


def _one_of(options):
    return lambda value: value if isinstance(value, str) and value in options else None


def _filters(value):
    value = clean_filters(value)
    return value if len(_dump(value).encode()) <= MAX_FILTERS else None


# who a setting belongs to, and a function returning the cleaned value, or None to refuse it.
# Each is kept as [value, when it was chosen], and the newest wins.
SETTINGS = {"gender": ("group", _one_of(GENDERS)), "reveal": ("owner", _one_of(REVEAL)),
            "filters": ("owner", _filters),  # "owner": the group's, but only its owner may change it
            "order": ("member", _one_of(ORDERS)), "period": ("member", _one_of(PERIODS))}


class App:
    def __init__(self, db_path, names, password="", admin_password=""):
        self.password = password  # needed to start a group, not to join one
        self.admin_password = admin_password
        self.deleted = pathlib.Path(db_path).parent / "deleted"
        self.names = names
        self.lock = threading.RLock()
        self.db = open_db(db_path)
        self.hits = {}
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
                self.hits = {k: v for k, v in self.hits.items() if v[-1] > now - 600}
            recent = [t for t in self.hits.get(client, ()) if t > now - window]
            if len(recent) >= limit:
                raise ApiError(429, "slow_down")
            if count:
                self.hits[client] = recent + [now]

    def tidy(self):
        """Deletes what has had its time. Runs at the start and then every day."""
        now = time.monotonic()
        with self.lock, self.db:
            self.hits = {k: v for k, v in self.hits.items() if v[-1] > now - 600}
            self.db.execute("DELETE FROM groups WHERE used < ?", (int(time.time()) - UNUSED,))
        for file in self.deleted.glob("*.json"):
            if file.stat().st_mtime < time.time() - REGRET:
                file.unlink()

    # sessions and groups

    def member(self, token):
        row = token and self.one(
            "SELECT m.id, m.settings, m.group_code AS code FROM sessions s"
            " JOIN members m ON m.id = s.member_id WHERE s.token_hash = ?", _hash(token))
        if not row:
            raise ApiError(401, "no_session")
        return row

    def _login(self, member_id):
        token = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO sessions VALUES(?, ?)", (_hash(token), member_id))
        self.db.execute("DELETE FROM sessions WHERE member_id = ? AND rowid NOT IN (SELECT rowid"
                        " FROM sessions WHERE member_id = ? ORDER BY rowid DESC LIMIT ?)",
                        (member_id, member_id, MAX_SESSIONS))
        return token

    def _add_member(self, code, nickname):
        return self.db.execute(
            "INSERT INTO members(group_code, nickname, created) VALUES(?, ?, ?)",
            (code, nickname, int(time.time()))).lastrowid

    def create(self, body):
        if self.password:
            given = body.get("password")
            if not given or not isinstance(given, str):
                raise ApiError(403, "need_password")
            if not hmac.compare_digest(given.strip().encode(), self.password.encode()):
                raise ApiError(403, "wrong_password")
        nickname = _nickname(body)
        now = int(time.time())
        settings = {"gender": [_choice(body, "gender", GENDERS), now * 1000],
                    "reveal": [_choice(body, "reveal", REVEAL), now * 1000],
                    "filters": [clean_filters({}), 0]}
        self.tidy()
        pages, size = self.one("PRAGMA page_count")[0], self.one("PRAGMA page_size")[0]
        if pages * size > MAX_DB:
            raise ApiError(507, "full")
        with self.lock, self.db:
            code = _new_code()
            self.db.execute("INSERT INTO groups VALUES(?, NULL, ?, ?, ?)",
                            (code, _dump(settings), now, now))
            member = self._add_member(code, nickname)
            self.db.execute("UPDATE groups SET owner = ? WHERE code = ?", (member, code))
            return self._login(member)

    def new_code(self, me):
        """The old code and links with it stop working. Phones in the group stay."""
        with self.lock, self.db:
            if self.one("SELECT owner FROM groups WHERE code = ?", me["code"])[0] != me["id"]:
                raise ApiError(403, "owner_only")
            code = _new_code()
            self.db.execute("PRAGMA defer_foreign_keys = ON")
            self.db.execute("UPDATE groups SET code = ? WHERE code = ?", (code, me["code"]))
            for table in ("members", "log"):
                self.db.execute(f"UPDATE {table} SET group_code = ? WHERE group_code = ?",
                                (code, me["code"]))
        return {"code": code}

    def lookup(self, body):
        code = "".join(c for c in str(body.get("code", "")).upper() if c.isalnum())
        if not self.one("SELECT 1 FROM groups WHERE code = ?", code):
            raise ApiError(404, "unknown_code")
        return {"code": code, "members": [{"id": m["id"], "nickname": m["nickname"]}
                                          for m in self._members(code)]}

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
        if "delete" in body:
            self._delete_group(body["delete"])
        elif "restore" in body:
            self._restore_group(body["restore"])
        elif "message" in body:
            self._set_message(body["message"])
        self.tidy()
        with self.lock:
            answers = dict(self.all("SELECT member_id, count(DISTINCT name) FROM log GROUP BY 1"))
            pages, size = self.one("PRAGMA page_count")[0], self.one("PRAGMA page_size")[0]
            groups = [{"id": _hash(g["code"]), "code": g["code"][:2] + "••••••",
                       "created": g["created"], "used": g["used"],
                       "members": [{"nickname": m["nickname"], "answers": answers.get(m["id"], 0)}
                                   for m in self._members(g["code"])]}
                      for g in self.all("SELECT * FROM groups ORDER BY used DESC, created DESC")]
        return {"groups": groups, "bytes": pages * size, "names": len(self.names.genders),
                "deleted": [{"id": f.stem, "at": int(f.stat().st_mtime),
                             "members": [m["nickname"] for m in _load(f)["members"]]}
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
            code = next((g["code"] for g in self.all("SELECT code FROM groups")
                         if _hash(g["code"]) == key), None)
            if not code:
                raise ApiError(404, "unknown_group")
            kept = {"version": len(STEPS)} | {table: [dict(r) for r in self.all(sql, code)]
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

    def _restore_group(self, name):
        file = next((f for f in self.deleted.glob("*.json") if f.stem == name), None)
        if not file:
            raise ApiError(404, "unknown_group")
        kept = _load(file)
        if kept["version"] != len(STEPS):
            raise ApiError(409, "other_version")
        with self.lock, self.db:
            self.db.execute("PRAGMA defer_foreign_keys = ON")
            for table in KEPT:  # numbers are never used twice, so they are still free
                for row in kept[table]:
                    self.db.execute(f"INSERT INTO {table}({', '.join(row)})"
                                    f" VALUES({', '.join('?' * len(row))})", tuple(row.values()))
            self.db.execute("UPDATE groups SET used = ? WHERE code = ?",
                            (int(time.time()), kept["groups"][0]["code"]))
        file.unlink()
        log.info("the administrator brought back %s", file.name)

    def _members(self, code):
        return self.all("SELECT * FROM members WHERE group_code = ? ORDER BY id", code)

    def join(self, body):
        """Join as someone new, or as an existing member (new phone, or the installed app, which
        on iPhone doesn't share cookies with Safari). Whoever has the code is trusted."""
        with self.lock, self.db:
            group = self.lookup(body)
            if body.get("member_id") is not None:
                if body["member_id"] not in [m["id"] for m in group["members"]]:
                    raise ApiError(404, "unknown_member")
                return self._login(body["member_id"])
            nickname = _nickname(body)
            if nickname.lower() in [m["nickname"].lower() for m in group["members"]]:
                raise ApiError(409, "nickname_taken")
            if len(group["members"]) >= MAX_MEMBERS:
                raise ApiError(409, "group_full")
            return self._login(self._add_member(group["code"], nickname))

    def leave(self, me):
        """Deletes the member and their answers, and the group with its last member. The filters
        pass to whoever has been in the group longest."""
        with self.lock, self.db:
            self.db.execute("DELETE FROM members WHERE id = ?", (me["id"],))
            left = self._members(me["code"])
            if not left:
                self.db.execute("DELETE FROM groups WHERE code = ?", (me["code"],))
            else:
                self.db.execute("UPDATE groups SET owner = ? WHERE code = ? AND owner = ?",
                                (left[0]["id"], me["code"], me["id"]))

    def state(self, me):
        group = self.one("SELECT * FROM groups WHERE code = ?", me["code"])
        return {"code": group["code"], "owner": group["owner"],
                "settings": json.loads(group["settings"]),
                "members": [{"id": m["id"], "nickname": m["nickname"],
                             "settings": json.loads(m["settings"])}
                            for m in self._members(me["code"])]}

    # synchronising

    def sync(self, me, body):
        """Takes what a phone has made since last time, and returns what it hasn't seen.

        in   v        protocol version
             since, last   how far the phone got: the rev and the id of the last answer it was sent
             state    the digest of the group's state it has
             answers  [[id, name, vote, at in ms], ...]: may be sent twice, the id tells
             set      {setting: [value, at], ...}
        out  rev, last, more   where to go on from, and whether to do so at once
             reset    the server doesn't know that place, because it lost data: the phone starts
                      over and sends all its own answers again
             changes  [[id, member, name, vote, at], ...]
             state, digest   the group, its settings and members, if it changed
             data     version of the names; now: the time here
             message  from the administrator to everyone: {id, at, da, en}, one language may be
                      missing; null when there is none
        """
        if type(body.get("v")) is not int or body["v"] < OLDEST:
            raise ApiError(426, "update")
        self.throttle(f"sync {me['id']}", 300, 60)
        now = int(time.time() * 1000)
        with self.lock, self.db:
            sent = self._store(me, body.get("answers"), now)
            self._set(me, body.get("set"), now)
            self.db.execute("UPDATE groups SET used = ? WHERE code = ? AND used < ?",
                            (now // 1000, me["code"], now // 1000 - 86400))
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
                "changes": [[r["id"], r["member_id"], r["name"], r["vote"], r["at"]] for r in rows
                            if r["member_id"] != me["id"] or r["id"] not in sent],
                "digest": digest, **({} if digest == body.get("state") else {"state": state})}

    def _store(self, me, answers, now):
        """Adds answers to the log and returns their ids. What makes no sense is left out."""
        ids, touched = set(), set()
        for item in answers[:MAX_ANSWERS] if isinstance(answers, list) else ():
            if not (isinstance(item, list) and len(item) == 4):
                continue
            key, name, vote, at = item
            if not (isinstance(key, str) and re.fullmatch(r"[\w-]{8,40}", key, re.A)
                    and name in self.names and (vote is None or isinstance(vote, str))
                    and vote in VOTES and type(at) is int):
                continue
            ids.add(key)
            added = self.db.execute(
                "INSERT OR IGNORE INTO log(group_code, member_id, id, name, vote, at)"
                " VALUES(?, ?, ?, ?, ?, ?)",
                (me["code"], me["id"], key, name, vote, max(0, min(at, now)))).rowcount
            if added:
                touched.add(name)
        for name in touched:
            self.db.execute(
                "DELETE FROM log WHERE member_id = ? AND name = ? AND rev NOT IN (SELECT rev"
                " FROM log WHERE member_id = ? AND name = ? ORDER BY at DESC, id DESC LIMIT ?)",
                (me["id"], name, me["id"], name, MAX_HISTORY))
        if touched and self.one("SELECT count(*) FROM log WHERE member_id = ?",
                                me["id"])[0] > MAX_LOG:
            raise ApiError(507, "full")  # and nothing of this request is kept
        return ids

    def _set(self, me, wanted, now):
        if not isinstance(wanted, dict) or not wanted:
            return
        group = self.one("SELECT * FROM groups WHERE code = ?", me["code"])
        stored = {"group": json.loads(group["settings"]), "member": json.loads(me["settings"])}
        for key, pair in wanted.items():
            if key not in SETTINGS or not (isinstance(pair, list) and len(pair) == 2
                                           and type(pair[1]) is int):
                continue
            whose, clean = SETTINGS[key]
            value, at = clean(pair[0]), min(pair[1], now)
            if value is None or whose == "owner" and group["owner"] != me["id"]:
                continue
            place = stored["member" if whose == "member" else "group"]
            if at >= place.get(key, (None, 0))[1]:
                place[key] = [value, at]
        self.db.execute("UPDATE groups SET settings = ? WHERE code = ?",
                        (_dump(stored["group"]), me["code"]))
        self.db.execute("UPDATE members SET settings = ? WHERE id = ?",
                        (_dump(stored["member"]), me["id"]))


def _dump(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _nickname(body):
    value = body.get("nickname")
    value = " ".join(value.split()) if isinstance(value, str) else ""
    if not 1 <= len(value) <= 30:
        raise ApiError(400, "bad_nickname")
    return value


def _choice(body, key, options):
    value = body.get(key)
    if not isinstance(value, str) or value not in options:
        raise ApiError(400, f"bad_{key}")
    return value


# ---------- HTTP ----------

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 120  # longer than a proxy keeps idle connections, so it never picks a dying one
    app = None
    trust_proxy = 0
    privacy = b""

    def do_GET(self):
        self.cookie = None  # connections are reused, behind a proxy even by different visitors
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return self.reply(200, {"ok": True})
        static = STATIC | ADMIN if self.app.admin_password else STATIC
        if path in static:
            filename, kind = static[path]
            body = (ROOT / "web" / filename).read_bytes()
            if path == "/sw.js":
                body = body.replace(b"__BUILD__", _build().encode())
            return self.send(200, body, kind)
        if path == "/source":
            return self.send(302, b"", "text/plain; charset=utf-8", location=SOURCE)
        if path == "/privacy":
            return self.send(200, self.privacy, "text/html; charset=utf-8")
        if path in self.app.names.files:
            raw, packed = self.app.names.files[path]
            return self.send(200, raw, "text/plain; charset=utf-8", packed=packed)
        self.reply(404, {"error": "not_found"})

    do_HEAD = do_GET

    def do_POST(self):
        self.cookie = None
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self.close_connection = True
            return self.reply(413, {"error": "bad_length"})
        raw = self.rfile.read(length)
        # Other sites can't send this content type without a CORS preflight, which we never allow.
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
            "/api/lookup": lambda: (app.throttle(self.client()), app.lookup(body))[1],
            "/api/join": lambda: self.start_session(app.join, body),
            "/api/code": lambda: app.new_code(self.me()),
            "/api/leave": lambda: (app.leave(self.me()), self.set_cookie("", 0), {})[2],
            "/api/sync": lambda: app.sync(self.me(), body),
            **({"/admin/api": lambda: app.admin(body, self.client())} if app.admin_password else {}),
        }.get(self.path.split("?", 1)[0]))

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

    def token(self):
        try:
            morsel = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
        except CookieError:
            return None
        return morsel.value if morsel else None

    def me(self):
        return self.app.member(self.token())

    def start_session(self, action, body):
        self.app.throttle(self.client())
        token = action(body)
        self.set_cookie(token, 400 * 24 * 3600)
        return {"me": self.app.member(token)["id"]}

    def set_cookie(self, value, age):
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

    def send(self, status, body, kind, cookie=None, packed=None, location=None):
        zipped = "gzip" in self.headers.get("Accept-Encoding", "") and len(body) > 1000 \
            and not kind.startswith("image/png")
        if zipped:
            body = packed or gzip.compress(body, 6)
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Vary", "Accept-Encoding")
        if zipped:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Cache-Control", "no-store" if "json;" in kind else "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        if location:
            self.send_header("Location", location)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def log_message(self, fmt, *args):
        log.debug(fmt, *args)


def _new_code():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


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
    tidied = 0

    def service_actions(self):  # called about twice a second
        if time.monotonic() - self.tidied < 86400:
            return
        self.tidied = time.monotonic()
        try:
            self.RequestHandlerClass.app.tidy()
        except Exception:
            log.exception("could not delete what is old; trying again tomorrow")


def make_server(db_path, names, host="127.0.0.1", port=8080, trust_proxy=0,
                password="", admin_password="", privacy=()):
    handler = type("BoundHandler", (Handler,),
                   {"app": App(db_path, names, password, admin_password),
                    "trust_proxy": trust_proxy, "privacy": privacy_page(*privacy)})
    server = Server((host, port), handler)
    server.tidied = time.monotonic()  # the app did it just now
    return server


def main():
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(message)s")
    names = Names(os.environ.get("DATA_DIR", ROOT / "data"))
    db_path = pathlib.Path(os.environ.get("DB_PATH", ROOT / "state" / "faellesnavn.db"))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8080"))
    server = make_server(db_path, names, host, port,
                         int(os.environ.get("TRUST_PROXY") or 0),
                         os.environ.get("CREATE_PASSWORD", "").strip(),
                         os.environ.get("ADMIN_PASSWORD", "").strip(),
                         [os.environ.get(key, "").strip()
                          for key in ("PRIVACY_CONTACT", "PRIVACY_NOTES_DA", "PRIVACY_NOTES_EN")])
    log.info("%d names loaded, listening on http://%s:%d", len(names.genders), host, port)
    server.serve_forever()


if __name__ == "__main__":
    main()
