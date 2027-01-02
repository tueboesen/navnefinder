"""The server: groups, the log of answers, and what happens to old data and old apps."""
import base64
import concurrent.futures
import contextlib
import gzip
import http.client
import socket
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import server  # noqa: E402


def seal(value):
    """Looks to the server like what the phones seal. Here it can be read, so the tests can check it."""
    return base64.urlsafe_b64encode(json.dumps(value).ljust(60).encode()).decode().rstrip("=")


def unseal(text):
    return json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))


def proof(text):
    return text.ljust(43, "-")


ANN = {"v": 2, "nickname": seal("Ann"), "device": seal("phone"),
       "settings": {"gender": [seal("boy"), 1], "reveal": [seal("after"), 1]}}


def write_names(folder, names=("Alma F", "Bo M", "Oscar M", "Kim U", "Karl-Emil M")):
    folder = pathlib.Path(folder)
    (folder / "names.tsv").write_text("".join(n.replace(" ", "\t") + "\n" for n in names))
    (folder / "births.tsv").write_text("# births per year 2006-2025\nOscar\tM\t"
                                       + ",".join(["5"] * 20) + "\n")
    (folder / "origins.jsonl").write_text('{"name": "Bo", "origins": ["nordic"], '
                                          '"text": {"en": ["A name", "https://x"]}}\n')
    (folder / "bearers.jsonl").write_text(
        '{"name": "Bo", "people": [["Bo B", "sanger", "singer", "https://y"]]}\n'
        '{"name": "Kim", "figures": [{"theme": "norse", "da": ["En gud", "https://z"]}]}\n')
    return server.Names(folder)


class Client:
    def __init__(self, port):
        self.port, self.cookie, self.set_cookie = port, None, None

    def call(self, path, body=None, headers=None):
        if isinstance(body, dict):
            body = {"v": 2, **body}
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
        data = self.ok("/api/sync", {"v": 2, **place, "answers": list(answers), **more})
        self.place = {"since": data["rev"], "last": data["last"]}
        return data

    def vote(self, name, vote, at=None, key=None):
        self.count = getattr(self, "count", 0) + 1
        return self.sync([[key or f"{id(self)}-{self.count}", seal([name, vote, at or self.count])]])

    def invite(self, kind="join", secret=None, **more):
        """Returns the proof, which stands for the link."""
        secret = proof(secret or f"{id(self)}-{time.monotonic_ns()}")
        if kind == "join" and "member" not in more:
            more = {"nickname": seal("Ben"), **more}
        elif "nickname" in more:
            more["nickname"] = seal(more["nickname"])
        self.invited = self.ok("/api/invite", {"kind": kind, "proof": secret, "lock": seal("key"), **more})["member"]
        return secret

    def accept(self, secret):
        self.id = self.ok("/api/accept", {"proof": secret, "device": seal("phone")})["me"]
        return self


class ServerTest(unittest.TestCase):
    trust_proxy = 0
    start_codes = False
    places = 0
    admin_password = ""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.server = server.make_server(pathlib.Path(self.dir.name) / "t.db",
                                         write_names(self.dir.name), port=0,
                                         trust_proxy=self.trust_proxy, start_codes=self.start_codes, places=self.places,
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
        b.accept(a.invite())
        return a, b


def short(data):
    return [(member, *unseal(value)[:2]) for _, member, value in data["changes"]]


def names(data):
    return [unseal(m["nickname"]) for m in data["state"]["members"]]


class SyncTest(ServerTest):
    def test_answers_travel_once(self):
        a, b = self.pair()
        self.assertEqual(a.vote("Bo", "yes")["changes"], [])  # not sent back to where it came from
        self.assertEqual(short(b.sync()), [(a.id, "Bo", "yes")])
        self.assertEqual(b.sync()["changes"], [])
        b.vote("Bo", "no")
        b.vote("Bo", None)
        self.assertEqual(short(a.sync()), [(b.id, "Bo", "no"), (b.id, "Bo", None)])

    def test_sending_twice_does_no_harm(self):
        a, b = self.pair()
        for _ in range(3):  # the reply got lost, so the phone tries again
            a.vote("Bo", "yes", at=5, key="the-same-id")
        self.assertEqual(short(b.sync()), [(a.id, "Bo", "yes")])

    def test_another_phone_of_the_same_person_gets_everything(self):
        a, b = self.pair()
        a.vote("Bo", "yes")
        b.vote("Kim", "no")
        phone = Client(self.port).accept(a.invite("device"))
        self.assertEqual(phone.id, a.id)
        self.assertEqual(short(phone.sync()), [(a.id, "Bo", "yes"), (b.id, "Kim", "no")])
        self.assertEqual([d["this"] for d in phone.sync()["state"]["devices"]], [False, True])
        a.sync()  # still logged in

    def test_long_logs_come_in_parts(self):
        a, b = self.pair()
        self.app.db.executemany(
            "INSERT INTO log(group_code, member_id, id, data)"
            f" SELECT group_code, id, ?, 'x' FROM members WHERE id = {a.id}",
            [(f"many-{i:05}",) for i in range(server.MAX_CHANGES + 5)])
        first, second = b.sync(), b.sync()
        self.assertEqual((len(first["changes"]), first["more"]), (server.MAX_CHANGES, True))
        self.assertEqual((len(second["changes"]), second["more"]), (5, False))

    def test_lost_data_makes_the_phones_start_over(self):
        a, b = self.pair()
        a.vote("Bo", "yes")
        a.vote("Kim", "yes")
        self.app.db.execute("DELETE FROM log WHERE rev = 2")  # an old backup was put back
        found = a.sync()
        self.assertTrue(found["reset"])
        self.assertEqual(short(found), [(a.id, "Bo", "yes")])
        self.assertFalse(a.sync()["reset"])
        # even when newer answers have taken the numbers over
        b.vote("Oscar", "yes")
        self.app.db.execute("UPDATE log SET id = 'something-else' WHERE member_id = ?", (b.id,))
        self.assertTrue(b.sync()["reset"])

    def test_only_sealed_answers_are_taken(self):
        a, b = self.pair()
        good = seal(["Bo", "yes", 1])
        a.sync([["good-one-1", good], ["good-one-2", "Bo"], ["x", good], 3, ["good-one-3"],
                ["good-one-4", "Bo", "yes", 1], ["good-one-5", [good]], ["good one 6", good],
                ["good-one-7", good + "!"], ["good-one-8", "A" * (server.MAX_SEALED + 1)]])
        self.assertEqual([c[0] for c in b.sync()["changes"]], ["good-one-1"])

    def test_state_comes_only_when_it_changed(self):
        a, b = self.pair()
        found = a.sync()
        self.assertEqual(names(found), ["Ann", "Ben"])
        self.assertNotIn("state", a.sync(state=found["digest"]))
        b.sync(set={"order": [seal("popular"), 5]})
        self.assertIn("state", a.sync(state=found["digest"]))

    def test_settings_newest_wins_and_only_the_owner_sets_filters(self):
        a, b = self.pair()
        now = int(time.time() * 1000)
        value = lambda state, key: unseal(state["settings"][key][0])
        a.sync(set={"filters": [seal("rare"), now], "order": [seal("smart"), now], "gender": ["girl", now],
                    "reveal": [seal("always"), now], "owner": [seal(b.id), now], "x": [seal(1), now]})
        state = b.sync(set={"filters": [seal("none"), now + 5], "reveal": [seal("never"), now + 5]})["state"]
        self.assertEqual([value(state, k) for k in ("filters", "reveal", "gender")], ["rare", "always", "boy"])
        self.assertEqual((state["owner"], set(state["settings"])), (a.id, {"filters", "reveal", "gender"}))
        self.assertEqual([m["settings"] for m in state["members"]], [{"order": [seal("smart"), now]}, {}])
        a.sync(set={"reveal": [seal("never"), now - 9]})
        self.assertEqual(value(a.sync(state=0)["state"], "reveal"), "always")
        a.ok("/api/leave", {})
        state = b.sync(set={"filters": [seal("short"), now]})["state"]
        self.assertEqual((state["owner"], value(state, "filters")), (b.id, "short"))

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
        a, _ = self.pair()
        a.sync(set={"filters": ["A" * (server.MAX_FILTERS + 1), 1]})
        self.assertNotIn("filters", a.sync(state=0)["state"]["settings"])

    def test_old_apps(self):
        """They can't read what is sealed, and must be told to get the new version."""
        a, _ = self.pair()
        request = json.loads((ROOT / "tests" / "old" / "sync-1.json").read_text())
        self.assertEqual(a.call("/api/sync", request), (426, {"error": "update"}))
        for path in ("sync", "create", "lookup", "join"):
            self.assertEqual(a.call(f"/api/{path}", {"v": 1})[0], 426, path)


class LimitTest(ServerTest):
    def test_answers_in_a_group(self):
        ann, ben = self.pair()
        with mock.patch.object(server, "MAX_LOG", 3):
            ann.vote("Bo", "yes")
            ann.vote("Kim", "no")
            ben.vote("Bo", "yes")
            status, data = ben.call("/api/sync", {"since": 0, "answers": [["one-too-many", seal(["Kim", "no", 9])]]})
            self.assertEqual((status, data["error"]), (507, "answers_full"))  # counted for the group, not for each
            self.assertEqual(len(ann.ok("/api/sync", {"since": 0})["changes"]), 3)  # and the rest is there

    def test_database(self):
        ann, _ = self.pair()
        with mock.patch.object(server, "MAX_DB", 1):
            self.assertEqual(Client(self.port).call("/api/create", ANN)[0], 507)
            ann.vote("Bo", "yes")  # those who are there go on


class GroupTest(ServerTest):
    def test_groups_are_separate(self):
        a, b = self.pair()
        other, _ = self.pair()
        a.vote("Bo", "no")
        self.assertEqual(other.sync()["changes"], [])
        before = a.sync(state=0)["state"]
        for path, body in (("member", {"nickname": seal("X")}), ("remove", {}),
                           ("invite", {"kind": "join", "proof": proof("x"), "lock": seal("key")})):
            self.assertEqual(other.call(f"/api/{path}", {**body, "member": b.id})[0], 404)
        other.ok("/api/bring", {"answers": [[b.id, "an-answer-1", seal(1)]]})
        self.assertEqual(a.sync(state=0)["state"], before)
        self.assertEqual(b.sync()["changes"], a.sync(since=0)["changes"])

    def test_leaving_deletes_answers_and_the_last_one_deletes_the_group(self):
        a, b = self.pair()
        secret = b.invite("device")
        a.vote("Bo", "no")
        b.sync()
        a.ok("/api/leave", {})
        self.assertEqual(a.call("/api/sync", {"v": 2})[0], 401)
        self.assertEqual(names(b.sync()), ["Ben"])
        b.ok("/api/leave", {})
        self.assertEqual(Client(self.port).call("/api/invitation", {"proof": secret})[0], 404)
        for table in ("groups", "invitations", "members", "sessions", "log"):
            self.assertEqual(self.app.one(f"SELECT count(*) FROM {table}")[0], 0, table)

    def test_only_groups_nobody_uses_are_deleted(self):
        a, b = self.pair()
        self.app.db.execute("UPDATE groups SET used = used - ?", (server.UNUSED - 86400,))
        self.app.tidy()
        a.sync()  # counts as use
        self.app.db.execute("UPDATE groups SET used = used - 90000")
        self.app.tidy()
        a.sync()
        self.app.db.execute("UPDATE groups SET used = used - ?", (server.UNUSED + 90000,))
        self.app.tidy()
        self.assertEqual(b.call("/api/sync", {"v": 2})[0], 401)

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
        a, b = self.pair()
        good = {"kind": "join", "proof": proof("x"), "lock": seal("key"), "nickname": seal("Cat")}
        for path, body, status in [
            ("/api/create", {**ANN, "nickname": "Ann"}, 400),
            ("/api/create", {**ANN, "device": None}, 400),
            ("/api/create", {**ANN, "others": [3]}, 400),
            ("/api/create", {**ANN, "others": [seal("x")] * server.MAX_MEMBERS}, 409),
            ("/api/invite", {**good, "kind": "x"}, 400), ("/api/invite", {**good, "proof": "x"}, 400),
            ("/api/invite", {**good, "lock": "key"}, 400), ("/api/invite", {**good, "nickname": "Cat"}, 400),
            ("/api/invite", {**good, "member": [1]}, 404), ("/api/invite", {**good, "member": a.id}, 404),
            ("/api/member", {"member": b.id, "nickname": "Ben"}, 400), ("/api/remove", {"member": a.id}, 404),
            ("/api/invitation", {"proof": [1]}, 404), ("/api/accept", {"proof": proof("no")}, 400),
            ("/api/seal", {"device": seal("x")}, 409), ("/api/logout", {"device": {}}, 200),
            ("/api/sync", {"since": "x", "answers": {}, "set": [1], "state": []}, 200),
            ("/api/sync", {"since": -4, "last": {}, "set": {"order": 3, "gender": []}}, 200),
            ("/api/sync", [], 400), ("/api/nothing", {}, 404), ("/../server.py", None, 404),
        ]:
            self.assertEqual(a.call(path, body)[0], status, (path, body))
        self.assertEqual(a.call("/api/leave", {}, {"Content-Type": "text/plain"})[0], 415)
        a.sync()

    def test_guessing_codes_is_slowed_down(self):
        c = Client(self.port)
        seen = {c.call("/api/invitation", {"proof": proof(str(i))})[0] for i in range(41)}
        self.assertEqual(seen, {404, 429})


class InvitationTest(ServerTest):
    def test_an_invitation_works_once(self):
        a, b = self.pair()
        secret = a.invite(nickname=seal("Cat"))
        waiting = a.sync()["state"]["members"][2]
        self.assertEqual((waiting["joined"], waiting["invited_by"], waiting["id"]), (None, a.id, a.invited))
        self.assertAlmostEqual(waiting["until"], time.time() + 7 * 86400, delta=5)
        c = Client(self.port)
        for _ in range(3):  # looking doesn't use it
            found = c.ok("/api/invitation", {"proof": secret})
        self.assertEqual((unseal(found["nickname"]), unseal(found["by"]), unseal(found["lock"]), found["kind"]),
                         ("Cat", "Ann", "key", "join"))
        c.accept(secret)
        self.assertEqual(c.id, waiting["id"])
        self.assertEqual(Client(self.port).call("/api/accept", {"proof": secret, "device": seal("x")})[0], 404)
        self.assertEqual(Client(self.port).call("/api/invitation", {"proof": secret})[0], 404)
        self.assertNotIn(secret, "\n".join(self.app.db.iterdump()))

    def test_a_recovery_code_works_until_there_is_a_new_one(self):
        a, _ = self.pair()
        first = a.invite("recovery")
        for _ in range(2):
            self.assertEqual(Client(self.port).accept(first).id, a.id)
        second = a.invite("recovery")
        self.assertEqual(Client(self.port).call("/api/accept", {"proof": first, "device": seal("x")})[0], 404)
        Client(self.port).accept(second)

    def test_they_get_too_old_and_a_new_one_replaces(self):
        a, _ = self.pair()
        first = a.invite(nickname=seal("Cat"))
        second = a.invite(member=a.invited)
        look = lambda secret: Client(self.port).call("/api/invitation", {"proof": secret})[0]
        self.assertEqual((look(first), look(second)), (404, 200))
        device, recovery = a.invite("device"), a.invite("recovery")
        self.app.db.execute("UPDATE invitations SET expires = expires - 16 * 60")
        self.assertEqual((look(second), look(device), look(recovery)), (200, 404, 200))
        self.app.db.execute("UPDATE invitations SET expires = expires - 7 * 86400")
        self.assertEqual((look(second), look(recovery)), (404, 200))
        self.app.tidy()
        state = a.sync(state=0)["state"]
        self.assertEqual((len(state["members"]), state["members"][2]["until"], state["recovery"]), (3, None, True))
        self.assertEqual(self.app.one("SELECT count(*) FROM invitations")[0], 1)

    def test_who_may_invite(self):
        a, b = self.pair()
        new = {"kind": "join", "proof": proof("x"), "lock": seal("key"), "nickname": seal("X")}
        self.assertEqual(b.call("/api/invite", new), (403, {"error": "owner_only"}))
        a.ok("/api/member", {"member": b.id, "may_invite": True})
        c = Client(self.port).accept(b.invite(nickname=seal("Cat"), may_invite=True))
        found = {m["id"]: m for m in a.sync()["state"]["members"]}[c.id]
        self.assertEqual((found["invited_by"], found["may_invite"]), (b.id, False))  # can't be passed on
        # a link for somebody who has joined lets its user in as them: only for the owner
        for who in (a.id, c.id):
            self.assertEqual(b.call("/api/invite", {**new, "member": who})[0], 403)
        b.invite(nickname=seal("Dan"))
        dan = b.invited
        again = b.invite(member=dan)
        a.invite(nickname=seal("Eve"))
        self.assertEqual(b.call("/api/invite", {**new, "member": a.invited})[0], 403)  # not theirs
        self.assertEqual(b.call("/api/remove", {"member": a.invited})[0], 403)
        self.assertEqual(b.call("/api/remove", {"member": c.id})[0], 403)  # has joined
        self.assertEqual(b.call("/api/member", {"member": dan, "nickname": seal("X")})[0], 403)
        a.ok("/api/member", {"member": b.id, "may_invite": False})
        self.assertEqual(b.call("/api/invite", {**new, "member": dan})[0], 403)
        b.ok("/api/remove", {"member": dan})
        self.assertEqual(Client(self.port).call("/api/invitation", {"proof": again})[0], 404)

    def test_removing_somebody(self):
        a, b = self.pair()
        b.vote("Bo", "yes")
        phone = Client(self.port).accept(b.invite("device"))
        recovery, device = b.invite("recovery"), b.invite("device")
        self.assertEqual(b.call("/api/remove", {"member": a.id})[0], 403)
        a.ok("/api/remove", {"member": b.id})
        self.assertEqual(names(a.sync()), ["Ann"])
        for client in (b, phone):
            self.assertEqual(client.call("/api/sync", {}), (401, {"error": "removed"}))
        for secret in (recovery, device):
            self.assertEqual(b.call("/api/accept", {"proof": secret, "device": seal("x")})[0], 404)
        self.assertEqual(self.app.one("SELECT count(*) FROM log")[0], 0)
        self.assertEqual(a.sync(since=0)["changes"], [])

    def test_ones_own_devices(self):
        a, b = self.pair()
        phone, tablet = (Client(self.port).accept(a.invite("device")) for _ in range(2))
        devices = a.sync()["state"]["devices"]
        self.assertEqual([(unseal(d["device"]), d["this"]) for d in devices],
                         [("phone", True), ("phone", False), ("phone", False)])
        self.assertEqual(len(b.sync()["state"]["devices"]), 1)  # others' are not shown
        b.ok("/api/logout", {"device": devices[1]["id"]})  # nor can they be logged out
        phone.sync()
        a.ok("/api/logout", {"device": devices[1]["id"]})
        self.assertEqual(phone.call("/api/sync", {}), (401, {"error": "logged_out"}))
        tablet.sync()
        a.ok("/api/logout", {"device": devices[0]["id"]})  # this one is left by leaving
        a.ok("/api/logout", {"device": "others"})
        self.assertEqual(tablet.call("/api/sync", {})[0], 401)
        a.sync()
        b.sync()

    def test_nobody_comes_back(self):
        a, b = self.pair()
        gone = lambda secret: self.assertEqual(Client(self.port).call("/api/accept", {"proof": secret, "device": seal("x")})[0], 404)
        for end in ({"may_invite": False}, None):
            a.ok("/api/member", {"member": b.id, "may_invite": True})
            spy = b.invite(nickname=seal("Spy"))
            a.ok(*(("/api/member", {"member": b.id, **end}) if end else ("/api/remove", {"member": b.id})))
            gone(spy)
        c = Client(self.port).accept(a.invite(nickname=seal("Cat")))
        as_cat = a.invite(member=c.id)
        a.ok("/api/member", {"member": c.id, "owner": True})
        gone(as_cat)
        # somebody has had one of my phones
        mine, thief = c.invite("recovery"), Client(self.port).accept(c.invite("device"))
        links = [thief.invite("recovery"), thief.invite("device")]
        c.ok("/api/logout", {"device": "others"})
        for secret in (mine, *links):
            gone(secret)
        self.assertFalse(c.sync(state=0)["state"]["recovery"])
        # a code made here stays
        mine, phone = c.invite("recovery"), Client(self.port).accept(c.invite("device"))
        c.ok("/api/logout", {"device": "others"})
        phone.accept(mine)
        c.ok("/api/leave", {})
        self.assertEqual(phone.call("/api/sync", {}), (401, {"error": "removed"}))

    def test_a_tab_that_is_behind(self):
        a, b = self.pair()
        status = a.call("/api/sync", {"me": b.id, "answers": [["an-answer-1", seal(1)]]})
        self.assertEqual(status, (409, {"error": "other_session"}))
        self.assertEqual(self.app.one("SELECT count(*) FROM log")[0], 0)
        a.sync(me=a.id)

    def test_handing_over(self):
        a, b = self.pair()
        a.invite(nickname=seal("Cat"))
        self.assertEqual(a.call("/api/member", {"member": a.invited, "owner": True})[0], 404)  # not here yet
        self.assertEqual(b.call("/api/member", {"member": a.id, "owner": True})[0], 403)
        a.ok("/api/member", {"member": b.id, "owner": True})
        self.assertEqual(a.sync()["state"]["owner"], b.id)
        self.assertEqual(a.call("/api/remove", {"member": b.id})[0], 403)
        c = Client(self.port).accept(b.invite(member=a.invited))
        b.ok("/api/leave", {"owner": c.id})
        self.assertEqual(a.sync()["state"]["owner"], c.id)
        a.ok("/api/leave", {"owner": a.id})  # says nothing when it isn't theirs to give
        self.assertEqual(c.sync()["state"]["owner"], c.id)

    def test_a_group_goes_on_in_a_new_one(self):
        a = Client(self.port)
        made = a.ok("/api/create", {**ANN, "others": [seal("Ben"), seal("Cat")]})
        a.id, (ben, cat) = made["me"], made["others"]
        answer = seal(["Bo", "yes", 1])
        a.ok("/api/bring", {"answers": [[ben, "ben-answer-1", answer], [cat, "cat-answer-1", answer],
                                        [a.id, "ann-answer-1", answer], [999, "xxx-answer-1", answer]]})
        b = Client(self.port).accept(a.invite(member=ben))
        self.assertEqual((b.id, short(b.sync())), (ben, [(ben, "Bo", "yes"), (cat, "Bo", "yes")]))
        # not once somebody is there, and never by others
        a.ok("/api/bring", {"answers": [[ben, "ben-answer-2", answer]]})
        self.assertEqual(b.call("/api/bring", {"answers": [[cat, "cat-answer-2", answer]]})[0], 403)
        self.assertEqual(self.app.one("SELECT count(*) FROM log")[0], 2)


class ConnectionTest(ServerTest):
    trust_proxy = 2  # Cloudflare, then our own

    def test_reused_connection_never_repeats_a_session_cookie(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        head = {"Content-Type": "application/json", "X-Forwarded-Proto": "https"}
        conn.request("POST", "/api/create", json.dumps(ANN), head)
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


    def test_only_the_app_may_call_from_elsewhere(self):
        def ask(method, path, body=None, **head):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            conn.request(method, path, body and json.dumps(body),
                         {"Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in head.items()}})
            res = conn.getresponse()
            raw = res.read()
            conn.close()
            return res.status, res.headers, json.loads(raw) if raw and "json" in res.headers["Content-Type"] else {}
        allow, creds = "Access-Control-Allow-Origin", "Access-Control-Allow-Credentials"
        for path, open_to_app in (("/api/sync", True), ("/data/names", True), ("/health", True),
                                  ("/", False), ("/admin/api", False), ("/privacy", False)):
            status, head, _ = ask("OPTIONS", path, Origin=server.APP)
            self.assertEqual((status, head[allow]), (204, server.APP) if open_to_app else (404, None), path)
            _, head, _ = ask("GET", path, Origin="https://evil.example")
            self.assertIn(head[allow], (None, server.APP))  # never the one who asks
            self.assertIsNone(head[creds])
        # the app gets its session in the answer, and no cookie
        status, head, ann = ask("POST", "/api/create", ANN, Origin=server.APP)
        self.assertEqual((status, head["Set-Cookie"]), (200, None))
        token = ann["token"]
        sync = {"v": 2, "me": ann["me"], "since": 0, "answers": [], "set": {}}
        self.assertEqual(ask("POST", "/api/sync", sync, Origin=server.APP, Authorization=f"Bearer {token}")[0], 200)
        # one kind of login never counts as the other
        cookie = f"{server.COOKIE}={token}"
        self.assertEqual(ask("POST", "/api/sync", sync, Origin=server.APP, Cookie=cookie)[0], 401)
        self.assertEqual(ask("POST", "/api/sync", sync, Authorization=f"Bearer {token}")[0], 401)
        self.assertEqual(ask("POST", "/api/sync", sync, Origin=server.APP, Authorization=f"Basic {token}")[0], 401)
        # a browser still gets the cookie, and never sees the token
        _, head, bo = ask("POST", "/api/create", ANN)
        self.assertIn(server.COOKIE, head["Set-Cookie"])
        self.assertNotIn("token", bo)

    def test_visitors_are_told_apart_behind_the_proxies(self):
        def guess(forwarded):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            conn.request("POST", "/api/invitation", '{"v": 2, "proof": "x"}',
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


class StartTest(ServerTest):
    start_codes, places, admin_password = True, 2, "secret"

    def admin(self, **body):
        return Client(self.port).ok("/admin/api", {"password": "secret", **body})

    def sync(self, client, me):
        return client.ok("/api/sync", {"v": 2, "me": me, "since": 0, "answers": [], "set": {}})

    def groups(self):
        return self.app.one("SELECT count(*) FROM groups")[0]

    def test_a_code_starts_one_group(self):
        a = Client(self.port)
        self.assertEqual(a.call("/api/create", ANN), (403, {"error": "need_start"}))
        self.assertEqual(a.ok("/api/places", {}), {"needed": True, "free": True})
        for wrong in ("AAAA-BBBB-CCCC", "x" * 500, "' OR 1", "æøå"):
            self.assertEqual(a.call("/api/create", {**ANN, "start": wrong})[0], 403)
        for wrong in (["a"], 1, None, " - "):
            self.assertEqual(a.call("/api/create", {**ANN, "start": wrong}), (403, {"error": "need_start"}))
        made = self.admin(start="  Mette   fra job ")
        code = made["new_start"]["code"]
        self.assertRegex(code, r"^([A-Z2-9]{4}-){2}[A-Z2-9]{4}$")
        self.assertNotIn(code, "".join(self.app.db.iterdump()))
        self.assertEqual([(s["note"], s["used"]) for s in made["starts"]], [("Mette fra job", 0)])
        a.id = a.ok("/api/create", {**ANN, "start": f" {code.lower().replace('-', ' ')} "})["me"]
        self.sync(a, a.id)
        self.assertEqual(Client(self.port).call("/api/create", {**ANN, "start": code}), (403, {"error": "wrong_start"}))
        Client(self.port).accept(a.invite())  # joining takes none
        self.assertEqual([(s["note"], s["used"]) for s in self.admin()["starts"]], [("Mette fra job", 1)])
        self.assertIsNone(self.app.one("SELECT start FROM groups")[0])  # nothing tells which group it was
        self.assertEqual(self.admin()["places"]["used"], 0)

    def test_a_lost_reply_does_not_cost_the_code(self):
        code = self.admin(start="")["new_start"]["code"]
        Client(self.port).ok("/api/create", {**ANN, "start": code})  # the phone never heard the answer
        b = Client(self.port)
        me = b.ok("/api/create", {**ANN, "start": code})["me"]
        self.assertEqual(self.groups(), 1)
        self.sync(b, me)
        self.assertEqual(b.call("/api/create", {**ANN, "start": code})[0], 403)
        self.assertEqual(self.groups(), 1)
        # a refused group uses nothing either
        other = self.admin(start="")["new_start"]["code"]
        self.assertEqual(b.call("/api/create", {**ANN, "nickname": "Ann", "start": other})[0], 400)
        b.ok("/api/create", {**ANN, "start": other})

    def test_codes_expire_and_can_be_cancelled(self):
        code = self.admin(start="a")["new_start"]["code"]
        with self.app.db:
            self.app.db.execute("UPDATE starts SET expires = ?", (int(time.time()) - 1,))
        self.assertEqual(Client(self.port).call("/api/create", {**ANN, "start": code})[0], 403)
        made = self.admin(start="b")
        self.admin(cancel=made["starts"][0]["id"])
        self.assertEqual(Client(self.port).call("/api/create", {**ANN, "start": made["new_start"]["code"]})[0], 403)
        self.assertEqual([s["note"] for s in self.admin()["starts"]], ["a"])
        with self.app.db:
            self.app.db.execute("UPDATE starts SET expires = ?", (int(time.time()) - 31 * 86400,))
        self.assertEqual(self.admin()["starts"], [])

    def test_free_places_run_out_and_can_be_changed(self):
        a = Client(self.port)
        codes = [a.ok("/api/signup", {})["code"] for _ in range(2)]
        self.assertEqual(a.call("/api/signup", {}), (409, {"error": "no_places"}))
        self.assertEqual(self.admin()["places"], {"total": 2, "used": 0, "held": 2, "left": 0})
        me = a.ok("/api/create", {**ANN, "start": codes[0]})["me"]
        self.sync(a, me)
        self.admin(cancel="free")  # only the one that wasn't used
        self.assertEqual(self.admin()["places"], {"total": 2, "used": 1, "held": 0, "left": 1})
        self.assertEqual(a.call("/api/create", {**ANN, "start": codes[1]})[0], 403)
        # a used place stays used when it is old, also when its group is gone
        with self.app.db:
            self.app.db.execute("UPDATE starts SET expires = 1")
            self.app.db.execute("DELETE FROM groups")
        self.assertEqual(self.admin(places=10)["places"]["left"], 9)
        self.assertEqual(self.admin(places=0)["places"]["left"], 0)
        self.assertEqual(a.ok("/api/places", {}), {"needed": True, "free": False})
        self.assertEqual(a.call("/api/signup", {})[0], 409)
        for wrong in (-1, 1.5, "7", None, True, 100_001):
            self.assertEqual(Client(self.port).call("/admin/api", {"password": "secret", "places": wrong})[0], 400)

    def test_one_address_cannot_take_all_places(self):
        self.admin(places=50)
        a = Client(self.port)
        seen = [a.call("/api/signup", {}) for _ in range(4)]
        self.assertEqual([s for s, _ in seen], [200, 200, 200, 429])
        self.assertEqual(seen[3][1], {"error": "enough_codes"})
        self.app.tidy()
        self.assertEqual(a.call("/api/signup", {})[0], 429)
        self.assertEqual(self.admin()["places"]["left"], 47)

    def test_places_never_go_below_nothing_at_the_same_time(self):
        self.admin(places=5)
        self.app.throttle = lambda *a, **k: None
        with concurrent.futures.ThreadPoolExecutor(12) as pool:
            seen = list(pool.map(lambda _: Client(self.port).call("/api/signup", {})[0], range(24)))
        self.assertEqual((seen.count(200), seen.count(409)), (5, 19))

    def test_guessing_is_slowed_down(self):
        a = Client(self.port)
        seen = [a.call("/api/create", {**ANN, "start": f"AAAA-BBBB-{i:04}"})[0] for i in range(41)]
        self.assertEqual((seen[39], seen[40]), (403, 429))

    def test_traffic_is_counted_without_telling_who(self):
        before = self.admin()
        a = Client(self.port)
        a.ok("/api/places", {})
        for path in ("/", "/data/names", "/health", "/nothing"):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            conn.request("GET", path)
            conn.getresponse().read()
            conn.close()
        data = self.admin()
        rows = {kind: numbers for _, kind, *numbers in data["traffic"]}
        self.assertEqual({k: rows[k][0] for k in ("pages", "names", "groups", "other")},
                         {"pages": 1, "names": 1, "groups": 1, "other": 1})
        self.assertGreater(rows["names"][2], 100)
        self.assertGreater(rows["groups"][1], 1)
        self.assertEqual(sum(r[3] for r in rows.values()), 0)
        self.assertEqual(data["sizes"][-1][0], data["today"])
        self.assertGreater(min(data["bytes"], data["disk"]), 0)
        self.assertNotIn("127.0.0.1", "".join(self.app.db.iterdump()))
        self.assertEqual(before["today"], data["today"])


class CrowdTest(ServerTest):
    def get(self, path, conn=None, **headers):
        conn = conn or http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", path, headers=headers)
        answer = conn.getresponse()
        return answer, answer.read(), conn

    def test_only_the_names_may_be_kept_by_a_proxy(self):
        for path in ("/data/names", "/data/texts", "/data/names?v=abc"):
            answer, _, conn = self.get(path)
            conn.close()
            self.assertIn("s-maxage=600", answer.headers["Cache-Control"])
            self.assertIn("max-age=0", answer.headers["Cache-Control"])
            self.assertIsNone(answer.headers["Set-Cookie"])
        for path in ("/", "/app.js", "/sw.js", "/privacy", "/health", "/data/nothing"):
            answer, _, conn = self.get(path)
            conn.close()
            self.assertIn(answer.headers["Cache-Control"], ("no-cache", "no-store"), path)

    def test_compressed_pages_are_the_same(self):
        for path in ("/app.js", "/privacy", "/sw.js", "/data/names"):
            _, plain, a = self.get(path)
            answer, packed, b = self.get(path, **{"Accept-Encoding": "gzip"})
            a.close(), b.close()
            if answer.headers["Content-Encoding"]:
                packed = gzip.decompress(packed)
            self.assertEqual(plain, packed, path)

    def test_a_full_server_says_so_and_recovers(self):
        self.server.most = 5
        held = [self.get("/health")[2] for _ in range(5)]  # the fifth is closed after its answer
        until = time.monotonic() + 5
        while self.server.open > 4 and time.monotonic() < until:
            time.sleep(0.01)
        self.assertEqual(self.server.open, 4)
        slow = socket.create_connection(("127.0.0.1", self.port))  # never says what it wants
        while self.server.open < 5 and time.monotonic() < until:
            time.sleep(0.01)
        answer, body, conn = self.get("/")
        conn.close()
        self.assertEqual((answer.status, answer.headers["Retry-After"]), (503, "20"))
        self.assertIn(b"Busy right now", body)
        answer, _, conn = self.get("/health")
        conn.close()
        self.assertEqual(answer.status, 200)  # busy, not ill
        slow.close()
        for conn in held:
            conn.close()
        while self.server.open and time.monotonic() < until:
            time.sleep(0.01)
        self.assertEqual(self.server.open, 0)
        answer, _, conn = self.get("/")
        conn.close()
        self.assertEqual(answer.status, 200)


class OpenTest(ServerTest):
    def test_without_start_codes_anyone_can_start(self):
        a = Client(self.port)
        self.assertEqual(a.ok("/api/places", {}), {"needed": False, "free": False})
        self.assertEqual(a.call("/api/signup", {})[0], 409)
        a.ok("/api/create", ANN)

    def test_a_server_with_the_old_password_does_not_open_by_itself(self):
        run = subprocess.run([sys.executable, "-B", server.__file__], capture_output=True, text=True, timeout=20,
                             env={**os.environ, "CREATE_PASSWORD": "x", "DB_PATH": f"{self.dir.name}/o.db", "PORT": "0"})
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("START_CODES", run.stderr)

    def test_settings(self):
        def with_(**env):
            return mock.patch.dict(os.environ, env)
        for value, on in (("on", True), ("True", True), ("yes", True), ("1", True), ("off", False), ("0", False), (" ", False)):
            with with_(START_CODES=value):
                self.assertEqual(server.switch("START_CODES"), on, value)
        for value in ("onn", "2", "enabled"):  # a slip must not leave the server open
            with with_(START_CODES=value), self.assertRaisesRegex(SystemExit, "START_CODES must be on or off"):
                server.switch("START_CODES")
        for value, number in (("", 500), ("0", 0), (" 7 ", 7)):
            with with_(MAX_DATABASE_MB=value):
                self.assertEqual(server.number("MAX_DATABASE_MB", 500), number)
        for value in ("-1", "1.5", "true", "500 MB"):
            with with_(MAX_DATABASE_MB=value), self.assertRaisesRegex(SystemExit, "MAX_DATABASE_MB must be a whole number"):
                server.number("MAX_DATABASE_MB", 500)


class DatabaseTest(unittest.TestCase):
    """Data from every version that was ever used must survive an update of the server."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = pathlib.Path(self.dir.name) / "t.db"
        self.names = write_names(self.dir.name)

    def test_the_first_version(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db:
            db.executescript((ROOT / "tests" / "old" / "server-1.sql").read_text())
        app = server.App(self.path, self.names)
        self.addCleanup(app.db.close)
        self.assertEqual(len(list(self.path.parent.glob("t.db.version-0-*"))), 1)  # a copy first
        data = app.sync(app.member("old-token"), {"v": 2, "since": 0})
        changes = [[i, m, *json.loads(v)] for i, m, v in data["changes"]]
        self.assertEqual([c[1:4] for c in changes],
                         [[1, "Bo", "yes"], [1, "Bo", None], [1, "Bo", "maybe"],
                          [2, "Bo", "yes"], [2, "Gone", "yes"]])
        self.assertEqual([c[0] for c in changes], sorted(c[0] for c in changes))
        state = data["state"]
        self.assertEqual((state["code"], state["owner"], state["sealed"]), ("BX9PY6PP", 1, False))
        settings = {k: v[0] for k, v in state["settings"].items()}
        self.assertEqual((settings["gender"], settings["reveal"]), ("boy", "always"))
        self.assertEqual((settings["filters"]["standard"], settings["filters"]["own"][0]["name"]),
                         (["rare"], "K"))
        self.assertEqual(state["members"][0]["settings"]["order"][0], "popular")

    def test_a_readable_group_is_sealed(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db:
            db.executescript((ROOT / "tests" / "old" / "server-2.sql").read_text())
        app = server.App(self.path, self.names, admin_password="x")
        self.addCleanup(app.db.close)
        self.assertEqual(len(list(self.path.parent.glob("t.db.version-1-*"))), 1)
        ann, ben = app.member("ann-token"), app.member("ben-token")
        found = app.sync(ann, {"v": 2, "since": 0, "answers": [["ann-answer-9", seal("early")]]})
        self.assertEqual([c[0] for c in found["changes"]],
                         ["ann-answer-1", "ann-answer-2", "ann-answer-3", "ben-answer-1", "cat-answer-1"])
        members = [{"id": m["id"], "nickname": seal(m["nickname"]),
                    "settings": {k: [seal(v), at] for k, (v, at) in m["settings"].items()}}
                   for m in found["state"]["members"]]
        whole = {"v": 2, "device": seal("phone"), "members": members,
                 "settings": {k: [seal(v), at] for k, (v, at) in found["state"]["settings"].items()},
                 "answers": [[m, i, seal(json.loads(v))] for i, m, v in found["changes"]]
                 + [[1, "ann-answer-9", seal(["Kim", "yes", 9])], [2, "ben-answer-9", seal(0)]]}

        def refused(error, me, body):
            with self.assertRaises(server.ApiError) as caught:
                app.seal(me, body)
            self.assertEqual(caught.exception.key, error)
        refused("owner_only", ben, whole)
        refused("not_everything", ann, {**whole, "answers": whole["answers"][1:]})
        refused("not_everything", ann, {**whole, "members": members[1:]})
        self.assertEqual(app.sync(ann, {"v": 2, "since": 0})["changes"], found["changes"])
        with self.assertRaises(server.ApiError):  # no invitations with half of it readable
            app.invite(ann, {"v": 2, "kind": "device", "proof": proof("x"), "lock": seal("key")})
        app.seal(ann, whole)
        ann = app.member("ann-token")
        refused("already_sealed", ann, whole)
        after = app.sync(ann, {"v": 2, "since": 0})
        self.assertTrue(after["state"]["sealed"])
        self.assertNotEqual(after["state"]["code"], "BX9PY6PP")  # others may know the old one
        self.assertEqual([(c[0], unseal(c[2])) for c in after["changes"]],
                         [(i, json.loads(v)) for i, _, v in found["changes"]] + [("ann-answer-9", ["Kim", "yes", 9])])
        for file in (self.path, pathlib.Path(f"{self.path}-wal")):
            if file.exists():
                for word in (b"Oscar", b"Aksel", b"Ann", b"popular", b"rare", b"BX9PY6PP"):
                    self.assertNotIn(word, file.read_bytes(), file)
        # the readable copy from before is kept for 30 days
        [copy] = self.path.parent.glob("t.db.version-1-*")
        app.tidy()
        self.assertTrue(copy.exists())
        os.utime(copy, (time.time() - 31 * 86400,) * 2)
        app.tidy()
        self.assertFalse(copy.exists())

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
            other = write_names(folder, ["Bo M"])
        self.assertEqual(first.version, same.version)
        self.assertNotEqual(first.version, other.version)
        self.assertNotIn(b"Alma", other.files["/data/names"][0])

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
        rows, myths, alive = {}, {}, {}
        for line in lines:
            name, gender, origins, _, *births, themes, men, women = line.split("\t")
            self.assertLessEqual(set(filter(None, themes.split(","))), set(server.THEMES))
            if themes:
                myths[name] = themes
            self.assertTrue(name and name == name.strip() and gender in "MFU")
            self.assertLessEqual(set(filter(None, origins.split(","))), set(server.ORIGINS))
            self.assertLessEqual({b.count(",") for b in births if b}, {head["latest"] - 1985})
            rows[name] = [gender, origins, *births]
            alive[name] = [int(x.split(",")[-1] or 0) for x in (men, women)]
        self.assertGreater(sum(bool(r[2] or r[3]) for r in rows.values()), 3000)
        self.assertGreater(int(rows["Oscar"][2].split(",")[-1]), 300)
        self.assertIn("nordic", rows["Signe"][1])
        self.assertGreater(alive["Svend"][0], sum(map(int, rows["Svend"][2].split(","))))  # most are old
        texts = [json.loads(line) for line in
                 names.files["/data/texts"][0].decode().split("\n")[1:]]
        self.assertGreater(len(texts), 3000)
        self.assertEqual([myths.get(n) for n in ("Thor", "Sif", "Balder", "Noah", "Athena", "Kim")],
                         ["norse", "norse", "norse", "bible", "classical", None])
        undescribed = 0
        for name, _, *more in texts:
            for figure in more[0]["figures"] if more else ():
                self.assertTrue(set(figure) & {"da", "en"}, name)
            for who, danish, english, url in more[0]["people"] if more else ():
                # Svend Auken, Prins Svend or S.V. Auken; a few have no description
                self.assertTrue(re.match(rf"(\w+ )?{name}(?![\w-])|{name[0]}\.", who), (name, who))
                undescribed += not (danish or english)
                self.assertRegex(url, r"^https://(da|en)\.wikipedia\.org/wiki/.")
        self.assertLess(undescribed, 500)
        for _, text, *_ in texts:
            for words, *_ in text.values():
                self.assertNotRegex(words, r"^\W*(For alternative betydninger|Se også|Ikke at forv"
                                           r"|Denne artikel)|ingen kildehenvisninger i denne artik")


class AdminTest(ServerTest):
    admin_password = "long and secret"

    def ask(self, **body):
        return Client(self.port).ok("/admin/api", {"password": self.admin_password, **body})

    def test_what_it_shows(self):
        a, b = self.pair()
        a.vote("Bo", "yes")
        a.vote("Bo", "no")
        [group] = self.ask()["groups"]
        self.assertEqual((group["answers"], group["sealed"]), ([2, 0], True))
        for hidden in (seal("Ann"), "nickname", "settings", "data"):
            self.assertNotIn(hidden, json.dumps(self.ask()["groups"]))

    def test_delete_and_bring_back(self):
        a, b = self.pair()
        a.vote("Bo", "yes")
        secret = a.invite("recovery")
        other, _ = self.pair()
        before = {t: [dict(r) for r in self.app.all(f"SELECT * FROM {t} ORDER BY 1, 2")]
                  for t in server.KEPT}
        key = next(g["code"] for g in self.ask()["groups"] if sum(g["answers"]))
        data = self.ask(delete=key)
        self.assertEqual((len(data["groups"]), data["deleted"][0]["members"]), (1, 2))
        self.assertEqual(a.call("/api/sync", {})[0], 401)
        other.sync()  # the other group doesn't notice
        self.assertEqual({t: self.app.one(f"SELECT count(*) FROM {t}")[0] for t in server.KEPT},
                         {"groups": 1, "members": 2, "invitations": 0, "sessions": 2, "log": 0})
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
        Client(self.port).accept(secret)

    def test_a_readable_group_deleted_before_the_upgrade(self):
        self.app.deleted.mkdir()
        file = self.app.deleted / "20270101-000000-aaaaaaaa.json"
        old = {"version": 1, "groups": [{"code": "BX9PY6PP", "owner": 91, "settings": "{}", "created": 1, "used": 1}],
               "members": [{"id": 91, "group_code": "BX9PY6PP", "nickname": "Ann", "settings": "{}", "created": 1}],
               "sessions": [{"token_hash": server._hash("old"), "member_id": 91}],
               "log": [{"rev": 900, "group_code": "BX9PY6PP", "member_id": 91, "id": "ann-answer-1",
                        "name": "Bo", "vote": "yes", "at": 5}]}
        file.write_text(json.dumps(old))
        self.ask(restore=file.stem)
        found = self.app.sync(self.app.member("old"), {"v": 2})
        self.assertEqual((json.loads(found["changes"][0][2]), found["state"]["sealed"]), (["Bo", "yes", 5], False))
        file.write_text(json.dumps(old))
        os.utime(file, (time.time() - 31 * 86400,) * 2)
        self.app.tidy()
        self.assertFalse(file.exists())

    def test_a_group_deleted_before_there_were_start_codes(self):
        a, b = self.pair()
        a.vote("Bo", "yes")
        self.ask(delete=self.app.one("SELECT code FROM groups")[0])
        file, = self.app.deleted.glob("*.json")
        old = json.loads(file.read_text())
        old["version"] = 2
        del old["groups"][0]["start"]
        file.write_text(json.dumps(old))
        self.ask(restore=file.stem)
        self.assertEqual(short(b.sync()), [(a.id, "Bo", "yes")])

    def test_message(self):
        a, b = self.pair()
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
        self.ask(delete=self.ask()["groups"][0]["code"])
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
