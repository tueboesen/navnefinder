"""The texts in web/app.js: both languages complete, no key twice, none missing or unused."""
import collections
import json
import pathlib
import re
import unittest

SOURCE = (pathlib.Path(__file__).parent.parent / "web" / "app.js").read_text(encoding="utf-8")
STRING = r"'(?:[^'\\]|\\.)*'"
BUILT = ("all_", "look_", "light_", "o_", "m_", "f_", "h_", "u_", "p_", "c_", "s_", "ch_", "order_", "reveal_", "t_", "join_",
         "std_", "g_", "span_", "scale_", "e_", "x_", "eta", "every_", "notice_", "living_")  # looked up as t(`o_${...}`) and the like


def texts(language):
    block = re.search(rf"^  {language}: \{{\n(.*?)^  \}},$", SOURCE, re.S | re.M).group(1)
    rest = re.sub(STRING, "''", block)
    return re.findall(r"(\w+): (?:''|\[)", rest), dict(
        re.findall(rf"(\w+): ({STRING})", block))


class TextTest(unittest.TestCase):
    def test_keys(self):
        danish, english = texts("da")[0], texts("en")[0]
        for keys in (danish, english):
            twice = [k for k, n in collections.Counter(keys).items() if n > 1]
            self.assertEqual(twice, [])
        self.assertEqual(set(danish), set(english))
        code = SOURCE[SOURCE.index("const kept"):]
        used = set(re.findall(r"\bt\('(\w+)'", code))
        self.assertEqual(used - set(danish), set())
        mentioned = set(re.findall(r"'(\w+)'", code))
        self.assertEqual({k for k in danish if k not in mentioned and not k.startswith(BUILT)},
                         set())

    def test_our_own_texts(self):
        data = pathlib.Path(__file__).parent.parent / "data"
        origins = {row["name"]: row for row in map(json.loads, (data / "origins.jsonl").read_text(
            encoding="utf-8").splitlines())}
        for file, lang, other in (("danish.tsv", "da", "en"), ("english.tsv", "en", "da")):
            rows = [line.split("\t") for line in (data / file).read_text(encoding="utf-8").splitlines()
                    if not line.startswith("#")]
            self.assertEqual({len(row) for row in rows}, {2})
            self.assertEqual(len(rows), len({name for name, _ in rows}))
            for name, text in rows:  # built in, and with the source they are retold from
                self.assertEqual(origins[name]["text"][lang], [text, origins[name]["text"][other][1], 1])

    def test_store_texts(self):
        top = pathlib.Path(__file__).parent.parent
        gradle = (top / "android/app/build.gradle.kts").read_text(encoding="utf-8")
        version = re.search(r"versionCode = (\d+)", gradle)[1]
        for language in ("en-US", "da-DK"):
            for name, most in {"title": 50, "short_description": 80, "full_description": 4000, f"changelogs/{version}": 500}.items():
                text = (top / "fastlane/metadata/android" / language / f"{name}.txt").read_text(encoding="utf-8").strip()
                self.assertTrue(0 < len(text) <= most, (language, name, len(text)))
        docker = (top / "android/Dockerfile").read_text(encoding="utf-8")
        wrapper = (top / "android/gradle/wrapper/gradle-wrapper.properties").read_text(encoding="utf-8")
        for found in (re.search(r"gradle-[\d.]+-bin\.zip", wrapper)[0], re.search(r"Sha256Sum=(\w+)", wrapper)[1]):
            self.assertIn(found, docker)

    def test_same_placeholders_in_both_languages(self):
        danish, english = texts("da")[1], texts("en")[1]
        for key, text in danish.items():
            self.assertEqual(set(re.findall(r"\{\w+\}", text)),
                             set(re.findall(r"\{\w+\}", english[key])), key)


if __name__ == "__main__":
    unittest.main()
