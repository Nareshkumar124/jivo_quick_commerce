---
name: mac-ios-setup
description: "Set up this project on a Mac and build the iPhone (iOS) apps: Jivo Quick (customer, in.jivo.quick) and Jivo Rider (rider, in.jivo.rider) for TestFlight / the App Store. Use whenever someone on a Mac asks to set up the project, build the iPhone app, make an .ipa, or upload to App Store Connect."
---

# Set up on a Mac and build the iPhone apps

Only the two Flutter apps are built on the Mac. The backend stays on the live server
(`https://quick.jivo.in`); nothing else from this repo needs to run.

## 0. What the person must have
- A Mac (Apple silicon or Intel) with macOS that the current Xcode supports, ~40 GB free.
- An **Apple Developer account** (paid) with access to Jivo's team, and App Store Connect
  apps created for bundle ids `in.jivo.quick` (Jivo Quick) and `in.jivo.rider` (Jivo Rider).
- The private files sent separately (never in the project zip, never committed):
  - `GoogleService-Info.plist` for `in.jivo.quick` (Firebase, push). Optional for the rider
    until Jivo creates the rider iOS Firebase app.
  - The **Google Maps iOS key** (one line of text).

## 1. Install the tools (once)
```bash
xcode-select -p || true                       # Xcode: install from the App Store, open it once, accept the licence
sudo xcodebuild -runFirstLaunch
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"   # Homebrew, if missing
brew install cocoapods git
# Flutter: the project is pinned to Flutter 3.47.9 (Dart 3.13.7). Use exactly this version.
git clone https://github.com/flutter/flutter.git -b 3.47.9 ~/dev/flutter
echo 'export PATH="$HOME/dev/flutter/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc
flutter --version                             # must print "Flutter 3.47.9"
flutter doctor                                # Xcode + CocoaPods must be green; Android items can be ignored
```

## 2. Get the project
Either unzip the project zip you were sent, or `git clone https://github.com/Nareshkumar124/jivo_quick_commerce.git`
(needs repo access). Then, from the project root:
```bash
for d in packages/jivo_core packages/jivo_api customer_app rider_app; do (cd "$d" && flutter pub get --enforce-lockfile); done
```
`--enforce-lockfile` must succeed; never run `flutter pub upgrade` (versions are pinned).

## 3. Put the private files in place
```bash
# Firebase (customer)
cp /path/to/GoogleService-Info.plist customer_app/ios/Runner/GoogleService-Info.plist
# Rider Firebase plist (bundle in.jivo.rider), only when Jivo has made one; without it push is off
# cp /path/to/rider/GoogleService-Info.plist rider_app/ios/Runner/GoogleService-Info.plist
# Maps key: the gitignored MapsKey.xcconfig, read by both Xcode projects
echo "MAPS_API_KEY_IOS = PASTE_THE_KEY" > customer_app/ios/Flutter/MapsKey.xcconfig
echo "MAPS_API_KEY_IOS = PASTE_THE_KEY" > rider_app/ios/Flutter/MapsKey.xcconfig
git status --short   # these files must NOT show up (they are gitignored)
```
A plist whose `BUNDLE_ID` doesn't match the app fails the build on purpose. Without a
plist the app still runs (push off); without the Maps key it runs with manual address entry.
More detail: `customer_app/ios/README-ios.md` and `rider_app/ios/README-ios.md`.

## 4. Signing (once per app, in Xcode)
```bash
(cd customer_app/ios && pod install) && open customer_app/ios/Runner.xcworkspace
```
In Xcode: Runner target → **Signing & Capabilities** → tick "Automatically manage signing",
pick Jivo's **Team**, check the bundle id (`in.jivo.quick`). Customer app: keep **Push
Notifications** and **Background Modes → Remote notifications**. Repeat for
`rider_app/ios` (`in.jivo.rider`; Background Modes → Location updates). Close Xcode.

## 5. Build the store files
```bash
cd customer_app
flutter build ipa --release -t lib/main_prod.dart \
  --dart-define=API_BASE_URL=https://quick.jivo.in \
  --obfuscate --split-debug-info=build/symbols
# output: build/ios/ipa/*.ipa
cd ../rider_app
flutter build ipa --release -t lib/main_prod.dart \
  --dart-define=API_BASE_URL=https://quick.jivo.in \
  --obfuscate --split-debug-info=build/symbols
```
- Build from the terminal as above (from inside the app folder). Archiving from Xcode.app
  instead needs the rider's `PERMISSION_HANDLER_INFO_PLIST` note in `rider_app/ios/README-ios.md`.
- The first `pod install` creates `ios/Podfile.lock`: keep it.
- No `--flavor` on iOS: only the `Runner` scheme exists; `main_prod.dart` selects prod.
- The version comes from each app's `pubspec.yaml` (`version: x.y.z+build`). App Store
  Connect refuses a build number it has seen; bump `+N` in `pubspec.yaml` if it complains.
- Test on a real iPhone first: plug it in, `flutter run --release -t lib/main_prod.dart --dart-define=API_BASE_URL=https://quick.jivo.in`.

## 6. Upload
Open the **Transporter** app (Mac App Store), sign in with the Apple account, drag in the
`.ipa`, click Deliver. Then in App Store Connect → the app → TestFlight, wait for
processing, test, and submit for review. Push: in the Apple Developer account create an
**APNs key** and upload it in Firebase → Project settings → Cloud Messaging → Apple app.

## Troubleshooting
- `pod install` errors about the iOS version: open `ios/Podfile`, check `platform :ios, '…'`
  matches the README; run `pod repo update` then `pod install` again.
- "No profiles for 'in.jivo.…' were found": signing team not chosen (step 4), or the bundle
  id isn't registered in the Apple Developer account.
- Maps show blank: the Maps iOS key is missing or not allowed for the bundle id
  (Google Cloud → the key → iOS apps restriction must list `in.jivo.quick` / `in.jivo.rider`).
- The app can't log in: check `--dart-define=API_BASE_URL=https://quick.jivo.in` was passed.
- Never commit or send back `Secrets.xcconfig`, `GoogleService-Info.plist` or signing files.
