"""Collects what the Android app brings along: the pages, and the names as the server would send them.
Usage: python3 tools/pack.py FOLDER"""
# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import server  # noqa: E402

LEFT_OUT = {"/sw.js", "/.well-known/assetlinks.json", "/manifest.webmanifest", "/icon-180.png", "/icon-512.png"}  # for browsers


def main(folder):
    out = pathlib.Path(folder)
    shutil.rmtree(out, ignore_errors=True)
    (out / "data").mkdir(parents=True)
    for path, (filename, _) in server.STATIC.items():
        if path not in LEFT_OUT:
            shutil.copyfile(ROOT / "web" / filename, out / filename)
    for path, (raw, _) in server.Names(ROOT / "data").files.items():
        (out / path[1:]).write_bytes(raw)


if __name__ == "__main__":
    main(sys.argv[1])
