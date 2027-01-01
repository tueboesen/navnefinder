"""The server: groups, the log of answers, and what happens to old data and old apps."""
import contextlib
import gzip
import http.client
import json
import os
import pathlib
import sqlite3
import sys
import tempfile
import threading
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import server  # noqa: E402

ANN = {"nickname": "Ann", "gender": "boy", "reveal": "after"}


def write_names(folder, names=("Alma F", "Bo M", "Oscar M", "Kim U", "Karl-Emil M"), removed=()):
    folder = pathlib.Path(folder)
    (folder / "names.tsv").write_text("".join(n.replace(" ", "\t") + "\n" for n in names))
    (folder / "births.tsv").write_text("# births per year 2006-2025\nOscar\tM\t"
                                       + ",".join(["5"] * 20) + "\n")
    (folder / "origins.jsonl").write_text('{"name": "Bo", "origins": ["nordic"], '
                                          '"text": {"en": ["A name", "https://x"]}}\n')
    (folder / "bearers.jsonl").write_text(
        '{"name": "Bo", "people": [["Bo B", "sanger", "singer", "https://y"]]}\n'
        '{"name": "Kim", "figures": [{"theme": "norse", "da": ["En gud", "https://z"]}]}\n')
    (folder / "removed.tsv").write_text("".join(n + "\n" for n in removed))
    return server.Names(folder)


class Client:
    def __init__(self, port):
        self.port, self.cookie, self.set_cookie = port, None, None

    def call(self, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        head = {"Content-Type": "application/json", **(headers or {})}
        if self.cookie:
            head["Cookie"] = self.cookie
        conn.request("GET" if body is None else "POST", path,
                     None if body is None else json.dumps(body), head)
        res = conn.getresponse()
        raw = res.read()
        self.set_cookie = res.getheader("Set-Cookie")
        if self.set_cookie:
            self.cookie = self.set_cookie.split(";")[0]
        conn.close()
        return res.status, json.loads(raw)

    def ok(self, path, body=None):
        status, data = self.call(path, body)
        assert status == 200, (path, status, data)
        return data

    def sync(self, answers=(), **more):
        """Like a phone: remembers how far it got."""
        place = getattr(self, "place", {"since": 0, "last": None})
        data = self.ok("/api/sync", {"v": 1, **place, "answers": list(answers), **more})
        self.place = {"since": data["rev"], "last": data["last"]}
        return data

    def vote(self, name, vote, at=None, key=None):
        self.count = getattr(self, "count", 0) + 1
        return self.sync([[key or f"{id(self)}-{self.count}", name, vote,
                           at or int(time.time() * 1000)]])


class ServerTest(unittest.TestCase):
    trust_proxy = 0
    password = ""
    admin_password = ""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.server = server.make_server(pathlib.Path(self.dir.name) / "t.db",
                                         write_names(self.dir.name, removed=["Gone"]), port=0,
                                         trust_proxy=self.trust_proxy, password=self.password,
                                         admin_password=self.admin_password)
        self.port = self.server.server_address[1]
        self.app = self.server.RequestHandlerClass.app
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02},
                         daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.app.db.close()

    def pair(self):
        a, b = Client(self.port), Client(self.port)
        a.id = a.ok("/api/create", ANN)["me"]
        code = a.sync()["state"]["code"]
        b.id = b.ok("/api/join", {"code": code, "nickname": "Ben"})["me"]
        return a, b, code


def short(data):
    return [(member, name, vote) for _, member, name, vote, _ in data["changes"]]


class SyncTest(ServerTest):
    def test_answers_travel_once(self):
        a, b, _ = self.pair()
        self.assertEqual(a.vote("Bo", "yes")["changes"], [])  # not sent back to where it came from
        self.assertEqual(short(b.sync()), [(a.id, "Bo", "yes")])
        self.assertEqual(b.sync()["changes"], [])
        b.vote("Bo", "no")
        b.vote("Bo", None)
        self.assertEqual(short(a.sync()), [(b.id, "Bo", "no"), (b.id, "Bo", None)])

    def test_sending_twice_does_no_harm(self):
        a, b, _ = self.pair()
        for _ in range(3):  # the reply got lost, so the phone tries again
            a.vote("Bo", "yes", at=5, key="the-same-id")
        self.assertEqual(short(b.sync()), [(a.id, "Bo", "yes")])

    def test_another_phone_of_the_same_person_gets_everything(self):
        a, b, code = self.pair()
        a.vote("Bo", "yes")
        b.vote("Kim", "no")
        phone = Client(self.port)
        members = phone.ok("/api/lookup", {"code": f" {code[:4].lower()} {code[4:]} "})["members"]
        self.assertEqual([m["nickname"] for m in members], ["Ann", "Ben"])
        phone.ok("/api/join", {"code": code, "member_id": a.id})
        self.assertEqual(short(phone.sync()), [(a.id, "Bo", "yes"), (b.id, "Kim", "no")])
        a.sync()  # still logged in

    def test_long_logs_come_in_parts(self):
        a, b, _ = self.pair()
        self.app.db.executemany(
            "INSERT INTO log(group_code, member_id, id, name, vote, at)"
            " SELECT group_code, id, ?, 'Bo', 'no', 1 FROM members WHERE nickname = 'Ann'",
            [(f"many-{i:05}",) for i in range(server.MAX_CHANGES + 5)])
        first, second = b.sync(), b.sync()
        self.assertEqual((len(first["changes"]), first["more"]), (server.MAX_CHANGES, True))
        self.assertEqual((len(second["changes"]), second["more"]), (5, False))

    def test_lost_data_makes_the_phones_start_over(self):
        a, b, _ = self.pair()
        a.vote("Bo", "yes")
        a.vote("Kim", "yes")
        self.app.db.execute("DELETE FROM log WHERE name = 'Kim'")  # an old backup was put back
        found = a.sync()
        self.assertTrue(found["reset"])
        self.assertEqual(short(found), [(a.id, "Bo", "yes")])
        self.assertFalse(a.sync()["reset"])
        # even when newer answers have taken the numbers over
        b.vote("Oscar", "yes")
        self.app.db.execute("UPDATE log SET id = 'something-else' WHERE name = 'Oscar'")
        self.assertTrue(b.sync()["reset"])

    def test_strange_answers_are_left_out(self):
        a, b, _ = self.pair()
        now = int(time.time() * 1000)
        good = ["good-one-1", "Gone", "yes", now + 10**9]  # once approved, and a clock far ahead
        a.sync([good, ["good-one-2", "Nope", "yes", 1], ["x", "Bo", "yes", 1], 3, ["good-one-3"],
                ["good-one-4", "Bo", "never", 1], ["good-one-5", "Bo", ["yes"], 1],
                ["good-one-6", ["Bo"], "yes", 1], ["good-one-7", "Bo", "yes", "1"],
                ["good one 8", "Bo", "yes", 1]])
        self.assertEqual([c[0] for c in b.sync()["changes"]], ["good-one-1"])
        self.assertLessEqual(self.app.one("SELECT at FROM log")[0], int(time.time() * 1000))

    def test_history_is_limited_but_the_newest_answers_stay(self):
        a, b, _ = self.pair()
        a.sync([[f"answer-{i:03}", "Bo", "yes", i] for i in range(50)])
        kept = [c[4] for c in b.sync()["changes"]]
        self.assertEqual(sorted(kept), list(range(50 - server.MAX_HISTORY, 50)))

    def test_state_comes_only_when_it_changed(self):
        a, b, _ = self.pair()
        found = a.sync()
        self.assertEqual([m["nickname"] for m in found["state"]["members"]], ["Ann", "Ben"])
        self.assertNotIn("state", a.sync(state=found["digest"]))
        b.sync(set={"order": ["popular", 5]})
        self.assertIn("state", a.sync(state=found["digest"]))

    def test_settings_newest_wins_and_only_the_owner_sets_filters(self):
        a, b, _ = self.pair()
        now = int(time.time() * 1000)
        a.sync(set={"filters": [{"standard": ["rare", "x"], "own": [3]}, now], "order": ["smart", now],
                    "reveal": ["always", now], "gender": ["nonsense", now], "owner": [b.id, now]})
        state = b.sync(set={"filters": [{"standard": []}, now + 5], "reveal": ["never", now - 9]})["state"]
        self.assertEqual(state["settings"]["filters"][0], {"standard": ["rare"], "own": []})
        self.assertEqual((state["settings"]["reveal"][0], state["settings"]["gender"][0]),
                         ("always", "boy"))
        self.assertEqual((state["owner"], [m["settings"] for m in state["members"]]),
                         (a.id, [{"order": ["smart", now]}, {}]))
        state = b.sync(set={"reveal": ["never", now], "gender": ["girl", now]})["state"]
        self.assertEqual((state["settings"]["reveal"][0], state["settings"]["gender"][0]),
                         ("always", "girl"))  # when answers show is the owner's choice too
        a.ok("/api/leave", {})
        state = b.sync(set={"filters": [{"standard": ["short"]}, now]})["state"]
        self.assertEqual((state["owner"], state["settings"]["filters"][0]["standard"]),
                         (b.id, ["short"]))

    def test_filters_are_cleaned_and_limited(self):
        def rule(kind, **values):
            return {"type": kind, **values}
        found = server.clean_filters({"own": [{"rules": [3, rule("x"), rule(["births"]), rule(
            "births", min="3", max=-1, span=[1], count={}, on=0)]}]})["own"][0]["rules"]
        self.assertEqual(found, [{"type": "births", "on": True, "not": False, "min": None,
                                  "max": None, "span": 1, "count": "total"}])
        deep = rule("unisex")
        for _ in range(100):
            deep = {"type": "group", "rules": [deep]}

        def size(node):
            return 1 + sum(map(size, node.get("rules", ())))
        wide = {"rules": [{"type": "group", "rules": [rule("unisex")] * 20}] * 20}
        deep, wide = server.clean_filters({"own": [deep, wide]})["own"]
        self.assertLess(size(deep), 12)
        self.assertEqual(size(wide) - 1, server.MAX_NODES)
        a, _, _ = self.pair()
        huge = [{"rules": [rule("contains", text=" ".join([c * 20] * 20)) for c in "abcdefgh" * 7]}]
        a.sync(set={"filters": [{"own": huge * 3}, int(time.time() * 1000)]})
        self.assertEqual(a.sync(state=0)["state"]["settings"]["filters"][0]["own"], [])

    def test_old_apps(self):
        """What the first released app sends must always work, or be answered with `update`."""
        a, _, _ = self.pair()
        request = json.loads((ROOT / "tests" / "old" / "sync-1.json").read_text())
        status, data = a.call("/api/sync", request)
        if server.OLDEST > 1:
            self.assertEqual((status, data), (426, {"error": "update"}))
        else:
            self.assertEqual(status, 200)
            self.assertLessEqual({"now", "data", "me", "reset", "more", "rev", "last", "changes",
                                  "digest", "state"}, set(data))
            self.assertEqual(self.app.one("SELECT name, vote FROM log")[:], ("Bo", "yes"))
        self.assertEqual(a.call("/api/sync", {})[0], 426)


class GroupTest(ServerTest):
    def test_groups_are_separate(self):
        a, _, _ = self.pair()
        other = Client(self.port)
        other.ok("/api/create", {**ANN, "nickname": "Zoe"})
        code = other.sync()["state"]["code"]
        a.vote("Bo", "no")
        self.assertEqual(other.sync()["changes"], [])
        status, _ = Client(self.port).call("/api/join", {"code": code, "member_id": a.id})
        self.assertEqual(status, 404)

    def test_new_code(self):
        a, b, old = self.pair()
        a.vote("Bo", "yes")
        self.assertEqual(b.call("/api/code", {}), (403, {"error": "owner_only"}))
        new = a.ok("/api/code", {})["code"]
        self.assertNotEqual(new, old)
        self.assertEqual(Client(self.port).call("/api/lookup", {"code": old})[0], 404)
        found = b.sync()
        self.assertEqual((found["state"]["code"], short(found)), (new, [(a.id, "Bo", "yes")]))
        Client(self.port).ok("/api/join", {"code": new, "nickname": "Cat"})
        self.assertFalse(a.sync()["reset"])

    def test_leaving_deletes_answers_and_the_last_one_deletes_the_group(self):
        a, b, code = self.pair()
        a.vote("Bo", "no")
        b.sync()
        a.ok("/api/leave", {})
        self.assertEqual(a.call("/api/sync", {"v": 1})[0], 401)
        self.assertEqual([m["nickname"] for m in b.sync()["state"]["members"]], ["Ben"])
        b.ok("/api/leave", {})
        self.assertEqual(Client(self.port).call("/api/lookup", {"code": code})[0], 404)
        for table in ("groups", "members", "sessions", "log"):
            self.assertEqual(self.app.one(f"SELECT count(*) FROM {table}")[0], 0, table)

    def test_only_groups_nobody_uses_are_deleted(self):
        a, b, code = self.pair()
        self.app.db.execute("UPDATE groups SET used = used - ?", (server.UNUSED - 86400,))
        self.app.tidy()
        a.sync()  # counts as use
        self.app.db.execute("UPDATE groups SET used = used - 90000")
        self.app.tidy()
        a.sync()
        self.app.db.execute("UPDATE groups SET used = used - ?", (server.UNUSED + 90000,))
        self.app.tidy()
        self.assertEqual(b.call("/api/sync", {"v": 1})[0], 401)

    def test_old_groups_go_every_day_while_it_runs(self):
        self.pair()
        self.app.hits = {"someone": [time.monotonic() - 700], "now": [time.monotonic()]}
        self.app.db.execute("UPDATE groups SET used = used - ?", (server.UNUSED + 60,))
        time.sleep(0.1)
        self.assertEqual(self.app.one("SELECT count(*) FROM groups")[0], 1)
        self.server.tidied -= 86400
        for _ in range(100):
            if not self.app.one("SELECT count(*) FROM groups")[0]:
                break
            time.sleep(0.02)
        self.assertEqual(self.app.one("SELECT count(*) FROM log")[0], 0)
        self.assertEqual(self.app.one("SELECT count(*) FROM groups")[0], 0)
        self.assertEqual(list(self.app.hits), ["now"])  # addresses don't stay in memory either

    def test_the_texts_tell_the_truth(self):
        self.assertEqual((server.UNUSED // 86400, server.REGRET // 86400), (366, 90))
        for file, texts in (("app.js", ("i 12 måneder", "for 12 months")),
                            ("privacy.html", ("i 12 måneder", "for 12 months", "i 90 dage", "for 90 days"))):
            page = (ROOT / "web" / file).read_text(encoding="utf-8")
            for text in texts:
                self.assertIn(text, page)

    def test_privacy_page(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", "/privacy")
        res = conn.getresponse()
        page = res.read().decode()
        conn.close()
        self.assertEqual((res.status, res.getheader("Content-Type")), (200, "text/html; charset=utf-8"))
        self.assertIn("Whoever runs this server hasn&#x27;t said", page)
        page = server.privacy_page("Ann <a@b.dk>", "Her & nu", "Here & now").decode()
        self.assertEqual(page.count("Ann &lt;a@b.dk&gt;"), 2)
        self.assertIn("Her &amp; nu", page)
        self.assertIn("Here &amp; now", page)
        self.assertNotIn("<!--", page)

    def test_the_way_to_the_source(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", "/source")
        res = conn.getresponse()
        self.assertEqual((res.status, res.getheader("Location"), res.read()), (302, server.SOURCE, b""))
        conn.close()

    def test_bad_input(self):
        a, _, code = self.pair()
        for path, body, status in [
            ("/api/create", {**ANN, "nickname": " "}, 400),
            ("/api/create", {**ANN, "nickname": "x" * 31}, 400),
            ("/api/create", {**ANN, "gender": ["boy"]}, 400),
            ("/api/create", {**ANN, "reveal": "maybe"}, 400),
            ("/api/create", {"nickname": "Ann", "gender": "boy"}, 400),
            ("/api/join", {"code": code, "nickname": "ann"}, 409),
            ("/api/join", {"code": code, "member_id": [1]}, 404),
            ("/api/sync", {"v": 1, "since": "x", "answers": {}, "set": [1], "state": []}, 200),
            ("/api/sync", {"v": 1, "since": -4, "last": {}, "set": {"order": 3, "gender": []}}, 200),
            ("/api/sync", [], 400), ("/api/nothing", {}, 404), ("/../server.py", None, 404),
        ]:
            self.assertEqual(a.call(path, body)[0], status, (path, body))
        self.assertEqual(a.call("/api/leave", {}, {"Content-Type": "text/plain"})[0], 415)
        a.sync()

    def test_guessing_codes_is_slowed_down(self):
        c = Client(self.port)
        seen = {c.call("/api/lookup", {"code": "AAAAAAAA"})[0] for _ in range(41)}
        self.assertEqual(seen, {404, 429})


class ConnectionTest(ServerTest):
    trust_proxy = 2  # Cloudflare, then our own

    def test_reused_connection_never_repeats_a_session_cookie(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        head = {"Content-Type": "application/json", "X-Forwarded-Proto": "https"}
        ann = {"nickname": "Ann", "gender": "boy", "reveal": "after"}
        conn.request("POST", "/api/create", json.dumps(ann), head)
        res = conn.getresponse()
        res.read()
        cookie = res.getheader("Set-Cookie")
        for part in ("HttpOnly", "SameSite=Lax", "Secure"):
            self.assertIn(part, cookie)
        sock = conn.sock
        for method, path, kind in (("GET", "/health", ""), ("POST", "/api/sync", "text/plain"),
                                   ("GET", "/", ""), ("GET", "/data/names", "")):
            conn.request(method, path, "{}" if method == "POST" else None, {"Content-Type": kind})
            res = conn.getresponse()
            res.read()
            self.assertIsNone(res.getheader("Set-Cookie"), path)
        self.assertIs(conn.sock, sock, "the connection was not reused, so this proved nothing")
        conn.close()


    def test_visitors_are_told_apart_behind_the_proxies(self):
        def guess(forwarded):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            conn.request("POST", "/api/lookup", '{"code": "AAAAAAAA"}',
                         {"Content-Type": "application/json", "X-Forwarded-For": forwarded})
            status = conn.getresponse().status
            conn.close()
            return status
        # a made-up address in front changes nothing, nor does another Cloudflare server
        seen = [guess(f"10.0.0.{i}, 203.0.113.7, 172.64.0.{i}") for i in range(41)]
        self.assertEqual((seen[39], seen[40]), (404, 429))
        self.assertEqual(guess("203.0.113.8, 172.64.0.1"), 404)
        self.assertEqual(guess("192.168.0.20"), 404)  # at home, past Cloudflare
        seen = [guess(f"2001:db8:1:2::{i:x}, 172.64.0.1") for i in range(41)]
        self.assertEqual(seen[40], 429)
        self.assertEqual(guess("2001:db8:1:3::1, 172.64.0.1"), 404)


class PasswordTest(ServerTest):
    password = "sesame æ"

    def test_only_starting_a_group_takes_the_password(self):
        a = Client(self.port)
        self.assertEqual(a.call("/api/create", ANN), (403, {"error": "need_password"}))
        for wrong in ("sesam", "SESAME Æ", ["sesame æ"], 1):
            self.assertEqual(a.call("/api/create", {**ANN, "password": wrong})[0], 403)
        self.assertEqual(self.app.one("SELECT count(*) FROM groups")[0], 0)
        a.ok("/api/create", {**ANN, "password": " sesame æ "})
        code = a.sync()["state"]["code"]
        Client(self.port).ok("/api/join", {"code": code, "nickname": "Ben"})

    def test_guessing_is_slowed_down(self):
        a = Client(self.port)
        seen = [a.call("/api/create", {**ANN, "password": str(i)})[0] for i in range(41)]
        self.assertEqual((seen[39], seen[40]), (403, 429))


class DatabaseTest(unittest.TestCase):
    """Data from every version that was ever used must survive an update of the server."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = pathlib.Path(self.dir.name) / "t.db"
        self.names = write_names(self.dir.name, removed=["Gone"])

    def test_the_first_version(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db:
            db.executescript((ROOT / "tests" / "old" / "server-1.sql").read_text())
        app = server.App(self.path, self.names)
        self.addCleanup(app.db.close)
        self.assertEqual(len(list(self.path.parent.glob("t.db.version-0-*"))), 1)  # a copy first
        data = app.sync(app.member("old-token"), {"v": 1, "since": 0})
        self.assertEqual(short(data), [(1, "Bo", "yes"), (1, "Bo", None), (1, "Bo", "maybe"),
                                       (2, "Bo", "yes"), (2, "Gone", "yes")])
        self.assertEqual([c[0] for c in data["changes"]], sorted(c[0] for c in data["changes"]))
        state = data["state"]
        self.assertEqual((state["code"], state["owner"]), ("BX9PY6PP", 1))
        settings = {k: v[0] for k, v in state["settings"].items()}
        self.assertEqual((settings["gender"], settings["reveal"]), ("boy", "always"))
        self.assertEqual((settings["filters"]["standard"], settings["filters"]["own"][0]["name"]),
                         (["rare"], "K"))
        self.assertEqual(state["members"][0]["settings"]["order"][0], "popular")

    def test_opening_again_changes_nothing(self):
        for _ in range(2):
            server.App(self.path, self.names).db.close()
        self.assertEqual(list(self.path.parent.glob("t.db.version-*")), [])

    def test_a_failed_upgrade_leaves_the_old_data(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db:
            db.executescript((ROOT / "tests" / "old" / "server-1.sql").read_text())
            db.execute("UPDATE members SET filters = 'not json'")
            db.commit()
        with self.assertRaises(ValueError):
            server.App(self.path, self.names)
        with contextlib.closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM votes").fetchone()[0], 3)

    def test_a_database_from_the_future_is_not_touched(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db:
            db.execute("PRAGMA user_version = 99")
        with self.assertRaises(SystemExit):
            server.App(self.path, self.names)


class NamesTest(unittest.TestCase):
    def test_danish_alphabet(self):
        names = ["Åse", "Ørn", "Æbbe", "Zoe", "Émile", "Emil", "Aase", "Özil", "Eva"]
        self.assertEqual(sorted(names, key=server.alphabetical),
                         ["Aase", "Emil", "Émile", "Eva", "Zoe", "Æbbe", "Ørn", "Özil", "Åse"])

    def test_version_follows_the_contents(self):
        with tempfile.TemporaryDirectory() as folder:
            first, same = write_names(folder), write_names(folder)
            other = write_names(folder, ["Bo M"], removed=["Kim"])
        self.assertEqual(first.version, same.version)
        self.assertNotEqual(first.version, other.version)
        self.assertTrue("Kim" in other and "Alma" not in other and ["Kim"] not in other)

    def test_the_date_of_the_list(self):
        with tempfile.TemporaryDirectory() as folder:
            head = lambda names: json.loads(names.files["/data/names"][0].decode().split("\n")[0])
            before = write_names(folder)
            self.assertIsNone(head(before)["updated"])
            (pathlib.Path(folder) / "updated.txt").write_text("2027-01-01\n")
            after = server.Names(folder)
            self.assertEqual(head(after)["updated"], "2027-01-01")
            self.assertNotEqual(before.version, after.version)  # so that the phones fetch it
        time.strptime((ROOT / "data" / "updated.txt").read_text().strip(), "%Y-%m-%d")

    def test_the_real_data(self):
        names = server.Names(ROOT / "data")
        raw, packed = names.files["/data/names"]
        self.assertEqual(gzip.decompress(packed), raw)
        head, *lines = raw.decode().split("\n")
        head = json.loads(head)
        self.assertEqual((head["format"], head["first"]), (1, 1985))
        self.assertGreaterEqual(head["latest"], 2025)
        self.assertGreater(len(lines), 50000)
        rows, myths = {}, {}
        for line in lines:
            name, gender, origins, _, *births, themes = line.split("\t")
            self.assertLessEqual(set(filter(None, themes.split(","))), set(server.THEMES))
            if themes:
                myths[name] = themes
            self.assertTrue(name and name == name.strip() and gender in "MFU")
            self.assertLessEqual(set(filter(None, origins.split(","))), set(server.ORIGINS))
            self.assertLessEqual({b.count(",") for b in births if b}, {head["latest"] - 1985})
            rows[name] = [gender, origins, *births]
        self.assertGreater(sum(bool(r[2] or r[3]) for r in rows.values()), 3000)
        self.assertGreater(int(rows["Oscar"][2].split(",")[-1]), 300)
        self.assertIn("nordic", rows["Signe"][1])
        texts = [json.loads(line) for line in
                 names.files["/data/texts"][0].decode().split("\n")[1:]]
        self.assertGreater(len(texts), 3000)
        self.assertEqual([myths.get(n) for n in ("Thor", "Sif", "Balder", "Noah", "Athena", "Kim")],
                         ["norse", "norse", "norse", "bible", "classical", None])
        for name, _, *more in texts:
            for figure in more[0]["figures"] if more else ():
                self.assertTrue(set(figure) & {"da", "en"}, name)
            for who, danish, english, url in more[0]["people"] if more else ():
                self.assertTrue(who.startswith(name) and (danish or english), who)
                self.assertRegex(url, r"^https://(da|en)\.wikipedia\.org/wiki/.")
        for _, text, *_ in texts:
            for words, *_ in text.values():
                self.assertNotRegex(words, r"^\W*(For alternative betydninger|Se også|Ikke at forv"
                                           r"|Denne artikel)|ingen kildehenvisninger i denne artik")


class AdminTest(ServerTest):
    admin_password = "long and secret"

    def ask(self, **body):
        return Client(self.port).ok("/admin/api", {"password": self.admin_password, **body})

    def test_what_it_shows(self):
        a, b, code = self.pair()
        a.vote("Bo", "yes")
        a.vote("Bo", "no")
        [group] = self.ask()["groups"]
        self.assertEqual(group["members"], [{"nickname": "Ann", "answers": 1},
                                            {"nickname": "Ben", "answers": 0}])
        self.assertNotIn(code, json.dumps(self.ask()))
        self.assertNotIn("Bo", json.dumps(self.ask()))

    def test_delete_and_bring_back(self):
        a, b, code = self.pair()
        a.vote("Bo", "yes")
        other, *_ = self.pair()
        before = {t: [dict(r) for r in self.app.all(f"SELECT * FROM {t} ORDER BY 1, 2")]
                  for t in server.KEPT}
        key = next(g["id"] for g in self.ask()["groups"] if g["members"][0]["answers"])
        data = self.ask(delete=key)
        self.assertEqual((len(data["groups"]), data["deleted"][0]["members"]), (1, ["Ann", "Ben"]))
        self.assertEqual(a.call("/api/sync", {"v": 1})[0], 401)
        other.sync()  # the other group doesn't notice
        self.assertEqual({t: self.app.one(f"SELECT count(*) FROM {t}")[0] for t in server.KEPT},
                         {"groups": 1, "members": 2, "sessions": 2, "log": 0})
        [file] = self.app.deleted.iterdir()
        self.assertEqual(file.stat().st_mode & 0o777, 0o600)
        self.assertEqual(Client(self.port).call("/admin/api", {
            "password": self.admin_password, "delete": key})[0], 404)
        self.pair()  # new ones in between
        data = self.ask(restore=data["deleted"][0]["id"])
        self.assertEqual((len(data["groups"]), data["deleted"]), (3, []))
        for table, rows in before.items():
            now = [dict(r) for r in self.app.all(f"SELECT * FROM {table}")]
            for row in rows:
                row.pop("used", None)
                self.assertTrue(any(row.items() <= n.items() for n in now), (table, row))
        self.assertEqual(a.vote("Kim", "maybe")["reset"], False)  # goes on where it was
        self.assertEqual(short(b.sync()), [(a.id, "Bo", "yes"), (a.id, "Kim", "maybe")])

    def test_message(self):
        a, b, _ = self.pair()
        self.assertIsNone(a.sync()["message"])
        self.assertIsNone(self.ask()["message"])
        sent = self.ask(message={"da": " Hej <b> ", "en": "", "x": "y"})["message"]
        self.assertEqual((sent["da"], set(sent)), ("Hej <b>", {"id", "at", "da"}))
        self.assertEqual([a.sync()["message"], b.sync()["message"]], [sent, sent])
        for bad in ({}, {"da": " "}, {"da": 5}, {"en": "x" * 501}, "text", [1], 0, False):
            self.assertEqual(Client(self.port).call("/admin/api", {
                "password": self.admin_password, "message": bad})[0], 400, bad)
        self.assertEqual(Client(self.port).call("/admin/api", {"message": None})[0], 403)
        restarted = server.App(pathlib.Path(self.dir.name) / "t.db", self.app.names)
        self.assertEqual(restarted.message, sent)
        restarted.db.close()
        again = self.ask(message={"da": "Hej <b>", "en": "Hi"})["message"]
        self.assertNotEqual(again["id"], sent["id"])  # so it is shown again
        self.assertIsNone(self.ask(message=None)["message"])
        self.assertIsNone(self.ask(message=None)["message"])
        self.assertIsNone(a.sync()["message"])
        self.app.message_file.write_text("broken")
        with self.assertLogs("faellesnavn", "ERROR"):
            self.assertIsNone(self.app._read_message())

    def test_restore_takes_no_paths(self):
        for name in ("../t", "/etc/passwd", "", None, 5, ["x"]):
            self.assertEqual(Client(self.port).call("/admin/api", {
                "password": self.admin_password, "restore": name})[0], 404)

    def test_old_ones_go(self):
        self.pair()
        self.ask(delete=self.ask()["groups"][0]["id"])
        [file] = self.app.deleted.iterdir()
        old = time.time() - server.REGRET - 60
        os.utime(file, (old, old))
        self.assertEqual(self.ask()["deleted"], [])

    def test_guessing(self):
        c = Client(self.port)
        for wrong in ("", "Long and secret", None, 7, ["long and secret"]) * 2:
            self.assertEqual(c.call("/admin/api", {"password": wrong})[0], 403)
        self.assertEqual(c.call("/admin/api", {"password": self.admin_password})[0], 429)
        self.pair()  # everybody else goes on


class NoAdminTest(ServerTest):
    def test_there_is_no_page(self):
        c = Client(self.port)
        for path, body in (("/admin", None), ("/admin.js", None), ("/admin/api", {"password": ""})):
            self.assertEqual(c.call(path, body)[0], 404)


if __name__ == "__main__":
    unittest.main()
