# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""The parts of tools/ that decide something, without asking anyone on the internet."""
import bz2
import io
import json
import pathlib
import random
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "android")]
import build_bearers
import build_names
import build_origins
import compare
import readers

PAGE = '<table><thead><tr><th colspan="2">2026</th></tr></thead><tbody>{}</tbody></table>'


class ToolsTest(unittest.TestCase):
    def test_links_open_in_the_released_app(self):
        """What the server tells Android is the app as it is built, signed with the key we say."""
        [link] = json.loads((ROOT / "web/assetlinks.json").read_text())
        [key] = link["target"]["sha256_cert_fingerprints"]
        self.assertIn(key.replace(":", "").lower(), (ROOT / "docs/verify.md").read_text())
        self.assertIn(f'applicationId = "{link["target"]["package_name"]}"', (ROOT / "android/app/build.gradle.kts").read_text())

    def test_called(self):
        names = {"Svend", "Margrethe", "Christian", "Nikolaj", "Hans"}
        for title, name in {"Svend Tveskæg": "Svend", "Dronning Margrethe 2.": "Margrethe", "Svend": "Svend",
                            "Prins Christian (født 2005)": "Christian", "Sankt Nikolaj": "Nikolaj",
                            "H.C. Andersen": None, "Prins": None, "Hansen Hans": None}.items():
            self.assertEqual(build_bearers.called(title, names), name, title)

    def test_tidy(self):
        for text, tidied in {
                "Clippings + -y": "", "Diminutives + ie.": "",
                "Chloe (; Greek: Χλόη) is a name.": "Chloe (Greek: Χλόη) is a name.", "Ira ( or or ) is a name.": "Ira is a name.",
                "Olaf (, , or British ; Old Norse: Áleifr) is a name.": "Olaf (Old Norse: Áleifr) is a name.",
                "It means one rose, and.": "It means one rose.", "A form of Anton. Below is a list of.": "A form of Anton.",
                "A form of Adrian. Adrianus.": "A form of Adrian.", "A form of Ole. Steen Bille (d.": "A form of Ole.",
                "It means blessed [1].": "It means blessed.",
                "From Alexander + ine. It means “defender” (of men).": "From Alexander + ine. It means “defender” (of men)."}.items():
            self.assertEqual(build_origins.tidy(text), tidied)

    def test_the_origins_are_tidy(self):
        for line in (ROOT / "data" / "origins.jsonl").read_text(encoding="utf-8").splitlines():
            for text, *_ in json.loads(line).get("text", {}).values():
                self.assertEqual(build_origins.tidy(text), text)
                self.assertNotRegex(text, r"\(\s*[,;)]|^(Diminutive|Clipping)s? \+|,\.|, ,| and\.$")

    def test_suggested_origins(self):
        """Names we have, in order and once, origins the filters know, and a name isn't a form of itself."""
        names = {row.split("\t")[0] for row in (ROOT / "data" / "names.tsv").read_text(encoding="utf-8").splitlines()}
        texts = {row["name"] for row in map(json.loads, (ROOT / "data" / "origins.jsonl").read_text(encoding="utf-8").splitlines()) if row.get("text")}
        rows = [row.split("\t") for row in (ROOT / "data" / "suggested.tsv").read_text(encoding="utf-8").splitlines() if row[0] != "#"]
        self.assertEqual([row[0] for row in rows], sorted({row[0] for row in rows}))
        for name, origins, base, basis in rows:
            self.assertIn(name, names)
            self.assertLessEqual(set(origins.split(",")), set(build_origins.ORIGINS), name)
            self.assertNotEqual(name, base)
            self.assertIn(basis, ("ai", "text"))
            self.assertTrue(basis == "ai" or name in texts, name)

    def test_spelled_out(self):
        names = {"Hans", "Christian", "Carl", "Nikolaj"}
        labels = [{"id": f"Q{i}", "labels": {"mul": x}} for i, x in enumerate(["Hans", "Christian", "Carl", "Nikolaj"])]
        rows = [{"p": p, "i": i} for p, i in (("a", "Q0"), ("a", "Q1"), ("b", "Q1"), ("b", "Q2"), ("c", "Q0"))]
        found = {}
        with mock.patch.object(build_bearers, "entities", return_value=labels):
            build_bearers.spelled_out({"a": "H.C. Andersen", "b": "C.C. Ukendt", "c": "P.S. Andet"}, rows, names, found)
        self.assertEqual(found, {"a": ("Hans", "H.C. Andersen")})  # not when two fit, nor when none does

    def test_living(self):
        for rows, numbers in {
                "<tr><td>M&aelig;nd med fornavnet 'X'</td><td class=\"text-right\">11.720</td></tr>"
                "<tr><td>Kvinder med fornavnet 'X'</td><td class=\"text-right\">3</td></tr>": (2026, 11720, 3),
                "<tr><td>Der er f&aelig;rre end 3 m&aelig;nd med fornavnet 'X'</td><td></td></tr>": (2026, 1, 0),
                "<tr><td>Der er ingen med fornavnet 'X'</td><td></td></tr>": (2026, 0, 0)}.items():
            with mock.patch.object(build_names, "fetch", return_value=PAGE.format(rows)):
                self.assertEqual(build_names.living("X"), numbers)
        with mock.patch.object(build_names, "fetch", return_value=PAGE.format("<tr><td>Noget nyt</td><td>7</td></tr>")):
            self.assertRaises(ValueError, build_names.living, "X")

    def test_readers(self):
        """The part of one wiki is found in the middle of a big file, and every article in it counted once."""
        rng, lines = random.Random(1), []
        for wiki in ("aa.wikipedia", "da.wikibooks", "da.wikipedia", "de.wikipedia", "en.wikipedia", "fr.wikipedia"):
            for n in range(40000):
                hours = "".join(rng.choices("ABCDEFGH123456789", k=30))
                lines.append(f"{wiki} Side_{n:05} {n + 1} desktop {n % 7 + 1} {hours}")
                lines.append(f"{wiki} Side_{n:05} {n + 1} mobile-web 1 {hours}")
                lines.append(f"{wiki} Side_{n:05} null mobile-web 2 {hours}")
        packed = bz2.compress(("\n".join(lines) + "\n").encode())

        def get(url, first=None, last=None):
            return len(packed) if first is None else packed[first:last + 1]

        with tempfile.TemporaryDirectory() as folder, mock.patch.object(readers, "get", get), \
                mock.patch.object(readers, "print", create=True), \
                mock.patch.multiple(readers, PROBE=1_200_000, NEAR=1_300_000, PIECE=500_000):
            pages = readers.month_of("da.wikipedia", "2026-11", pathlib.Path(folder))
            self.assertEqual(pages, {f"Side {n:05}": [str(n + 1), n % 7 + 4] for n in range(40000)})

    def test_compare(self):
        """android/verify.sh must not miss a changed app, wherever the change is."""
        def app(files):
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as file:
                for name, text in files.items():
                    file.writestr(zipfile.ZipInfo(name), text)
            return out.getvalue()

        def sign(data, key=b"key", gap=b"\0" * 100):
            end = data.rindex(b"PK\x05\x06")
            start = struct.unpack_from("<I", data, end + 16)[0]
            pair = struct.pack("<QI", 4 + len(key), 0x7109871A) + key
            size = struct.pack("<Q", len(pair) + 24)
            files = data[:start] + gap + size + pair + size + compare.MAGIC
            return files + data[start:end + 16] + struct.pack("<I", len(files)) + data[end + 20:]

        good = app({"classes.dex": "code", "web/app.js": "pages"})
        bad = app({"classes.dex": "c0de", "web/app.js": "pages"})
        with tempfile.TemporaryDirectory() as folder:
            one, other = pathlib.Path(folder, "one.apk"), pathlib.Path(folder, "other.apk")
            one.write_bytes(good)
            for same in (good, sign(good), sign(good, b"another key", b"")):
                other.write_bytes(same)
                self.assertEqual(compare.differences(one, other), [])
            for name, changed in {"classes.dex: differs": sign(bad), "extra: only in": sign(app({
                    "classes.dex": "code", "web/app.js": "pages", "extra": "x"})),
                    "the files in them": sign(good, gap=b"hidden")}.items():
                other.write_bytes(changed)
                self.assertIn(name, compare.differences(one, other)[0])
            for broken in (good + b"more", b"not an app", sign(good)[:-30]):
                other.write_bytes(broken)
                self.assertRaises(ValueError, compare.differences, one, other)


if __name__ == "__main__":
    unittest.main()
