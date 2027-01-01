#!/usr/bin/env python3
# Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether two Android apps are the same but for the signature: python3 compare.py ONE.apk OTHER.apk

An APK is a zip file. The signature (APK Signature Scheme v2 and later) lies in a block of its own between the files and the
list of them, and the end of the zip file says where that list starts. Without the block, and the zeros that may fill up the
space before it, two builds of the same source must be the same, byte for byte."""
import pathlib
import struct
import sys
import zipfile

MAGIC = b"APK Sig Block 42"


def unsigned(path):
    data = pathlib.Path(path).read_bytes()
    end = data.rfind(b"PK\x05\x06")
    if end < 0 or len(data) < end + 22:
        raise ValueError(f"{path} is not an app")
    size, start = struct.unpack_from("<II", data, end + 12)
    if start + size != end or len(data) != end + 22 + struct.unpack_from("<H", data, end + 20)[0]:
        raise ValueError(f"{path}: something lies where nothing should")  # never ignore bytes we can't explain
    files, listing = data[:start], data[start:end]
    if files[-16:] == MAGIC:
        length = struct.unpack_from("<Q", files, start - 24)[0]
        first = start - length - 8
        if first < 0 or struct.unpack_from("<Q", files, first)[0] != length:
            raise ValueError(f"{path}: the signature is damaged")
        files = files[:first]
    # the zeros before the signature, after the last file: compared as if they weren't there
    return files.rstrip(b"\0"), listing, data[end:end + 16] + data[end + 20:]


def differences(one, other):
    """What differs, [] if they are the same."""
    if unsigned(one) == unsigned(other):
        return []
    with zipfile.ZipFile(one) as a, zipfile.ZipFile(other) as b:
        found = []
        for name in sorted({*a.namelist(), *b.namelist()}):
            if name not in a.namelist() or name not in b.namelist():
                found.append(f"{name}: only in {one if name in a.namelist() else other}")
            elif a.read(name) != b.read(name):
                found.append(f"{name}: differs")
    return found or ["the files in them are the same, but not how they are packed"]


if __name__ == "__main__":
    found = differences(*sys.argv[1:3])
    print("\n".join(found) if found else "the same, apart from the signature")
    sys.exit(bool(found))
