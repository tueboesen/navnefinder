#!/bin/sh
# Builds the Android app in a container: ./build.sh OUTPUT.apk [https://server]
# The server is filled in at the first start.
#
# It makes a test version, called "Navnefinder test", which installs beside the real one. Its key is made the first time, in KEYS
# (outside the repository); a phone only takes an update signed with the same one. UNSIGNED=tryout or UNSIGNED=release makes
# that version without a signature and without any key, which is what verify.sh compares with.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$1 server=${2:-} keys=${KEYS:-$HOME/.config/navnefinder} cache=${CACHE:-$HOME/.cache/navnefinder-android}
image=navnefinder-android variant=${UNSIGNED:-tryout}
case $variant in tryout|release) ;; *) echo "UNSIGNED is tryout or release" >&2; exit 2;; esac
docker build -q -t $image "$here" >/dev/null
mkdir -p "$cache/out"
run() { docker run --rm --user "$(id -u):$(id -g)" -e HOME=/cache -v "$cache:/cache" "$@"; }
if [ -z "${UNSIGNED:-}" ]; then
  mkdir -p "$keys"
  chmod 700 "$keys"
  if [ ! -f "$keys/test.jks" ]; then
    (umask 077; head -c 24 /dev/urandom | base64 | tr -d '/+=' > "$keys/test.password")
    run -v "$keys:/keys" $image sh -c 'umask 077; keytool -genkeypair -keystore /keys/test.jks -alias test -keyalg RSA -keysize 4096 -validity 10000 -dname CN=Navnefinder-test -storepass:file /keys/test.password' 2>/dev/null
  fi
  set -- -v "$keys:/keys:ro"
else
  set --
fi
# a copy inside the container, so that nothing is written here
run -v "$here/..:/src:ro" "$@" $image sh -ec '
  mkdir -p /tmp/work/tools && cd /src && cp -r server.py web data android /tmp/work && cp tools/pack.py /tmp/work/tools && cd /tmp/work/android
  if [ -d /keys ]; then export TEST_KEYSTORE=/keys/test.jks TEST_PASSWORD="$(cat /keys/test.password)"; fi
  case $2 in release) task=Release;; *) task=Tryout;; esac
  gradle --no-daemon -q "-PdefaultServer=$1" lint$task assemble$task >/dev/null
  cp app/build/outputs/apk/$2/app-$2*.apk /cache/out/app.apk' sh "$server" "$variant"
cp "$cache/out/app.apk" "$out"
echo "$out"
