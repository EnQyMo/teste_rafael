#!/bin/bash
# Installs what is needed to build EnQyMo/MHub-package's example APK and to read the
# phone's logcat: Flutter (stable), Android SDK (command-line tools, platform-tools/adb,
# platform 33, build-tools, NDK 27.0.12077973). JDK 17 comes from sdkman (already installed).
#
# No sudo. Installs to ~/dev/flutter and ~/Android/Sdk (about 6-8 GB). Run it again at any
# time: finished steps are skipped. Shows Google's Android SDK licenses and asks you to
# accept them, so run it in a normal terminal.
#
# After it ends:  source ~/dev/mhub-env.sh   (sets JAVA_HOME 17, ANDROID_HOME, PATH)
set -euo pipefail

FLUTTER_DIR=$HOME/dev/flutter
SDK=$HOME/Android/Sdk
JDK17=$HOME/.sdkman/candidates/java/17.0.20-tem
NDK=27.0.12077973 # example/android/app/build.gradle.kts

[ -x "$JDK17/bin/java" ] || { echo "JDK 17 not found at $JDK17"; exit 1; }
export JAVA_HOME=$JDK17

echo "== Flutter (stable)"
if [ ! -x "$FLUTTER_DIR/bin/flutter" ]; then
  mkdir -p "$(dirname "$FLUTTER_DIR")"
  git clone --depth 1 -b stable https://github.com/flutter/flutter.git "$FLUTTER_DIR"
fi

echo "== Android command-line tools"
if [ ! -x "$SDK/cmdline-tools/latest/bin/sdkmanager" ]; then
  # the build number in the file name changes; take the newest from Google's repository index
  ZIP=$(curl -fsS https://dl.google.com/android/repository/repository2-3.xml |
        grep -o 'commandlinetools-linux-[0-9]*_latest.zip' | sort -t- -k3 -n | tail -1)
  TMP=$(mktemp -d)
  curl -fL -o "$TMP/tools.zip" "https://dl.google.com/android/repository/$ZIP"
  unzip -q "$TMP/tools.zip" -d "$TMP"
  mkdir -p "$SDK/cmdline-tools"
  mv "$TMP/cmdline-tools" "$SDK/cmdline-tools/latest"
  rm -rf "$TMP"
fi

SM="$SDK/cmdline-tools/latest/bin/sdkmanager --sdk_root=$SDK"
echo "== Android SDK licenses (read and answer y)"
$SM --licenses
echo "== Android SDK packages"
$SM "platform-tools" "platforms;android-33" "build-tools;34.0.0" "ndk;$NDK"

cat > "$HOME/dev/mhub-env.sh" <<EOF
export JAVA_HOME=$JDK17
export ANDROID_HOME=$SDK
export PATH=$FLUTTER_DIR/bin:$SDK/platform-tools:$SDK/cmdline-tools/latest/bin:\$PATH
EOF
# shellcheck disable=SC1091
source "$HOME/dev/mhub-env.sh"

echo "== Flutter setup"
flutter --disable-analytics
flutter config --android-sdk "$SDK" --jdk-dir "$JDK17"
flutter precache --android
flutter doctor

echo
echo "Done. In each new terminal:  source ~/dev/mhub-env.sh"
echo "Check the phone (USB debugging on):  adb devices"
