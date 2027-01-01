# What is needed to build the Android app, so that nothing has to be installed: see build.sh.
# Building this image means accepting Google's licence terms for the Android SDK.
FROM eclipse-temurin:21-jdk
RUN apt-get update && apt-get install -y --no-install-recommends python3 unzip && rm -rf /var/lib/apt/lists/*
ENV ANDROID_HOME=/opt/android GRADLE_USER_HOME=/cache/gradle ANDROID_USER_HOME=/cache/android
RUN curl -fsSLo /tmp/t.zip https://dl.google.com/android/repository/commandlinetools-linux-17093898_latest.zip \
 && echo "c71a5ad028f8cd0ed744b0876beb0007f93d082a7ba3e215685bb2b6420da9d3  /tmp/t.zip" | sha256sum -c && mkdir -p /opt/android/cmdline-tools && unzip -q /tmp/t.zip -d /opt/android/cmdline-tools \
 && mv /opt/android/cmdline-tools/cmdline-tools /opt/android/cmdline-tools/latest && rm /tmp/t.zip \
 && yes | /opt/android/cmdline-tools/latest/bin/sdkmanager --licenses >/dev/null \
 && /opt/android/cmdline-tools/latest/bin/sdkmanager "platforms;android-36" "build-tools;36.0.0" >/dev/null
RUN curl -fsSLo /tmp/g.zip https://services.gradle.org/distributions/gradle-9.9.4-bin.zip \
 && echo "b2e9488498a2495d12f499d55c9a16fc48b1961ef051d384e13276e333de9f9b  /tmp/g.zip" | sha256sum -c && unzip -q /tmp/g.zip -d /opt && ln -s /opt/gradle-9.9.4/bin/gradle /usr/local/bin/gradle && rm /tmp/g.zip
RUN mkdir -p /cache && chmod 777 /cache
WORKDIR /src/android
