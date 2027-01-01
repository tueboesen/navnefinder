#!/bin/sh
# Makes the key that released versions are signed with, once and for all: ./release-key.sh
# It asks for a password, which is not written down anywhere. The key goes to KEYS, outside the repository.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
keys=${KEYS:-$HOME/.config/navnefinder}
if [ -e "$keys/release.jks" ]; then
  echo "There is a key already: $keys/release.jks. Apps signed with it can only be updated with it, so it stays." >&2
  exit 1
fi
docker build -q -t navnefinder-android "$here" >/dev/null
mkdir -p "$keys"
chmod 700 "$keys"
echo "Choose a password of at least 16 characters, and save it in your password manager first. Nothing shows while you type."
docker run --rm -it --network none --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$keys:/keys" navnefinder-android bash -ec '
  umask 077
  read -rsp "Password: " PW; echo
  read -rsp "Once more: " again; echo
  [ "$PW" = "$again" ] || { echo "They are not the same. Nothing was made."; exit 1; }
  [ ${#PW} -ge 16 ] || { echo "Too short. Nothing was made."; exit 1; }
  export PW
  keytool -genkeypair -keystore /tmp/release.jks -storetype PKCS12 -alias navnefinder -keyalg RSA -keysize 4096 \
    -validity 20000 -dname CN=Navnefinder -storepass:env PW 2>/dev/null
  keytool -exportcert -rfc -keystore /tmp/release.jks -alias navnefinder -storepass:env PW > /tmp/release.pem 2>/dev/null
  cp /tmp/release.pem /tmp/release.jks /keys/'
echo
echo "The key:          $keys/release.jks     (secret: keep two copies in other places, apart from the password)"
echo "Its certificate:  $keys/release.pem     (not secret)"
echo "Its fingerprint (SHA-256), for docs/verify.md:"
openssl x509 -in "$keys/release.pem" -noout -fingerprint -sha256 | sed 's/.*=//; s/://g' | tr A-F a-f
