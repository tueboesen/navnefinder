#!/bin/sh
# Builds the version people get, signed with the release key: ./release.sh OUTPUT.apk [https://server]
# It asks for the password of the key, which release-key.sh made. The server is filled in at the first start.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$1 server=${2:-} keys=${KEYS:-$HOME/.config/navnefinder}
[ -f "$keys/release.jks" ] || { echo "No key in $keys. Make it with release-key.sh." >&2; exit 1; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
echo "Building ..."
UNSIGNED=release "$here/build.sh" "$work/unsigned.apk" "$server" >/dev/null
# In a container without a network. --alignment-preserved: nothing but the signature is changed, or F-Droid can't check it.
docker run --rm -it --network none --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$keys/release.jks:/release.jks:ro" -v "$work:/work" \
  navnefinder-android /opt/android/build-tools/36.0.0/apksigner sign --ks /release.jks --ks-key-alias navnefinder \
  --alignment-preserved true --v1-signing-enabled false --v4-signing-enabled false --out /work/signed.apk /work/unsigned.apk
python3 "$here/compare.py" "$work/signed.apk" "$work/unsigned.apk" >/dev/null || { echo "Signing changed the app." >&2; exit 1; }
mine=$(openssl x509 -in "$keys/release.pem" -noout -fingerprint -sha256 | sed 's/.*=//; s/://g' | tr A-F a-f)
docker run --rm --network none -v "$work:/work:ro" navnefinder-android /opt/android/build-tools/36.0.0/apksigner verify --print-certs /work/signed.apk \
  | grep "certificate SHA-256 digest: $mine" >/dev/null || { echo "It is not signed with the key in $keys." >&2; exit 1; }
cp "$work/signed.apk" "$out"
echo "Signed with $mine"
(cd "$(dirname "$out")" && sha256sum "$(basename "$out")")
