#!/bin/sh
# Builds a test version of the Android app in a container: ./build.sh OUTPUT.apk [https://server]
# The server is filled in at the first start. The key is made the first time, in KEYS (outside the repository); a phone
# only takes an update signed with the same one.
set -eu
cd "$(dirname "$0")"
out=$1 server=${2:-} keys=${KEYS:-$HOME/.config/navnefinder}
image=navnefinder-android
docker build -q -t $image . >/dev/null
mkdir -p "$keys" "$HOME/.cache/navnefinder-android"
chmod 700 "$keys"
run() { docker run --rm --user "$(id -u):$(id -g)" -e HOME=/cache -v "$HOME/.cache/navnefinder-android:/cache" "$@"; }
if [ ! -f "$keys/test.jks" ]; then
  (umask 077; head -c 24 /dev/urandom | base64 | tr -d '/+=' > "$keys/test.password")
  run -v "$keys:/keys" $image sh -c 'umask 077; keytool -genkeypair -keystore /keys/test.jks -alias test -keyalg RSA -keysize 4096 -validity 10000 -dname CN=Navnefinder-test -storepass:file /keys/test.password' 2>/dev/null
fi
# a copy inside the container, so that nothing is written here
run -v "$(cd .. && pwd):/src:ro" -v "$keys:/keys:ro" -v "$HOME/.cache/navnefinder-android/out:/out" $image sh -ec '
  mkdir /tmp/work && cd /src && cp -r server.py web data tools android /tmp/work && cd /tmp/work/android
  export TEST_KEYSTORE=/keys/test.jks TEST_PASSWORD="$(cat /keys/test.password)"
  gradle --no-daemon -q "-PdefaultServer=$1" lintTryout assembleTryout
  cp app/build/outputs/apk/tryout/app-tryout.apk /out/' sh "$server"
cp "$HOME/.cache/navnefinder-android/out/app-tryout.apk" "$out"
echo "$out"
