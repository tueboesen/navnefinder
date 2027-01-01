#!/bin/sh
# Is this app built from this source code? ./verify.sh APP.apk [https://server]
# Builds the same version here and compares, and shows which key the app is signed with. See ../docs/verify.md.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
app=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
mine=$(mktemp -d)
trap 'rm -rf "$mine"' EXIT
docker build -q -t navnefinder-android "$here" >/dev/null
tool() { docker run --rm --network none -v "$app:/app.apk:ro" navnefinder-android "/opt/android/build-tools/36.0.0/$@"; }
case $(tool aapt2 dump packagename /app.apk) in *.tryout) variant=tryout;; *) variant=release;; esac
echo "Signed with:"
tool apksigner verify --print-certs /app.apk | grep "certificate SHA-256" || { echo "NOT a valid signature"; exit 1; }
echo "Building the same version ($variant) ..."
UNSIGNED=$variant "$here/build.sh" "$mine/app.apk" "${2:-}" >/dev/null
if python3 "$here/compare.py" "$app" "$mine/app.apk"; then
  echo "OK: this app is built from this source code."
else
  echo "NOT the same. Is this the source code of the same version, and the same server address?"
  exit 1
fi
