# What is needed to build the Android app, so that nothing has to be installed: see build.sh.
# Building this image means accepting Google's licence terms for the Android SDK: https://developer.android.com/studio/terms
# Everything that ends up in the app, or makes it, is the exact file named here. The libraries Gradle fetches are in
# gradle/verification-metadata.xml. That is what lets anyone build the same app: docs/verify.md.
FROM eclipse-temurin:21-jdk@sha256:a23dfdaf46f0fed2a5332565fe504fc02cfe0149ca68f6a58722ab96020cf68d
RUN apt-get update && apt-get install -y --no-install-recommends python3 unzip && rm -rf /var/lib/apt/lists/*
ENV ANDROID_HOME=/opt/android GRADLE_USER_HOME=/cache/gradle ANDROID_USER_HOME=/cache/android
RUN get() { curl -fsSLo /tmp/f.zip "$1" && echo "$2  /tmp/f.zip" | sha256sum -c && unzip -q /tmp/f.zip -d "$3" && rm /tmp/f.zip; } \
 && mkdir -p /opt/android/platforms /opt/android/build-tools \
 && get https://dl.google.com/android/repository/platform-36_r02.zip 37607369a28c5b640b3a7998868d45898ebcb777565a0e85f9acf36f29631d2e /opt/android/platforms \
 && get https://dl.google.com/android/repository/build-tools_r36_linux.zip 5d9ac77fb6ff43d9da518a337b4fcf8f9097113df531d99ccefe80ef7ce8250b /opt/android/build-tools \
 && mv /opt/android/build-tools/android-16 /opt/android/build-tools/36.0.0 \
 && get https://services.gradle.org/distributions/gradle-9.9.4-bin.zip b2e9488498a2495d12f499d55c9a16fc48b1961ef051d384e13276e333de9f9b /opt \
 && ln -s /opt/gradle-9.9.4/bin/gradle /usr/local/bin/gradle
RUN mkdir -p /cache && chmod 777 /cache
WORKDIR /src/android
