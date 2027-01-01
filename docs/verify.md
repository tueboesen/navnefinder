# Is the app really this source code?

What you can check, how, and what can't be checked.

## The app and the website are not the same

- **The Android app** brings all its code along. It gets only data from a server, never code. So if the app is the right one, a
  dishonest server can't read names or answers. It can still see how many members, devices and answers there are, hold data back,
  delete it, or show wrong facts about names. You can check the app as described below.
- **The website** is code that comes from the server, and it can be another one at every visit. Nobody can check from the outside what it
  hands out to you. Whoever runs the server, or breaks into it, could hand out pages that pass your key on. Use the app, or
  [run the server yourself](hosting.md), if you don't want to trust the one who runs it.

A version number, a name or a padlock in the browser proves nothing about this: a dishonest server would show the same.

## Check an app you have

You need an ordinary (x86-64) computer with Linux, Docker, Python 3 and the APK file. Get the source code of the same version, and build it to compare:

```sh
git clone https://github.com/tueboesen/navnefinder && cd navnefinder
git checkout v1.0                                   # the version of the app
android/verify.sh ~/Downloads/navnefinder.apk https://server.the.app.suggests
```

The address is the one the app fills in at the first start; leave it out if it fills in none. The first time takes some minutes. It
builds the same version without a signature and compares every byte with the file you have, apart from the signature. Then it says either

- `OK: this app is built from this source code`, or
- `NOT the same`, and which files differ. Check that version and address are right. If they are, don't use the app, and
  please tell us.

That says the app is the source code you have. Whether the source code is good, you have to read, or trust that others have.

## Who signed it

Android only installs an update if it is signed with the same key as the app you have. So it is the first installation that matters.
`verify.sh` shows the SHA-256 fingerprint of the key, and so does `apksigner verify --print-certs navnefinder.apk`.

Released versions are signed with the key that has this fingerprint:

    9a6663492cda46c9a8eb9dd9fe7cddbf3787fdcf7028d3428255da3639b25327

If yours shows another, it isn't from us. **There is no released version yet.** Test versions ("Navnefinder test") are signed with
another key and aren't for anyone but those who test.

## How it is made the same every time

- Everything that makes the app is the exact file we used, by its checksum: the container, Java, the Android SDK and Gradle in
  `android/Dockerfile`, and every library in `android/gradle/verification-metadata.xml`. The build stops if one has changed. Only
  Python and `unzip` come as Ubuntu has them that day: they copy the pages and unpack.
- No time, folder or git version is written into the app.
- The app has no libraries of its own but Kotlin's.

After a change of a version in `android/build.gradle.kts` or the `Dockerfile`, the list of libraries is made again with
`gradle --write-verification-metadata sha256 lintTryout assembleTryout lintRelease assembleRelease`, in the container. Look at what
changed in it before committing.

## When a version is released

1. All tests pass, and `versionCode` and `versionName` are raised.
2. The commit gets a signed tag, `v1.0`.
3. The app is built from that tag and signed with the release key by `android/release.sh`, and checked with `android/verify.sh`, on
   another computer as well.
4. The file and its SHA-256 go to the releases on GitHub.

`android/release-key.sh` made the release key, once. It is never on GitHub or on the server, and its password is only typed into a container
without a network. If it is lost, nobody can update the app they have; if it is stolen, someone else can.
