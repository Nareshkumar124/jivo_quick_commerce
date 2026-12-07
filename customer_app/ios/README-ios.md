# Jivo Quick: iOS store build (Mac)

How to build the customer app (`in.jivo.quick`, shown on the phone as
**Jivo Quick**) for TestFlight / the App Store. Everything here runs on a Mac;
the project was prepared on Windows, so the items under "Check on the first
Mac build" have not been run yet.

## 1. What you need

| Item | Where it comes from | Where it goes |
|---|---|---|
| Mac with current Xcode, CocoaPods (`brew install cocoapods`) | | |
| Flutter **3.47.9** exactly (`flutter --version`) | `git clone https://github.com/flutter/flutter.git -b 3.47.9` | on `PATH` |
| Apple Developer account in Jivo's team; App Store Connect app for `in.jivo.quick` | Jivo | Xcode → Settings → Accounts |
| **Team ID** (10 characters, Apple Developer → Membership) | Jivo | `ios/Flutter/Secrets.xcconfig` (optional, see 3) |
| **Google Maps key for iOS** (Maps SDK for iOS, restricted to iOS bundle id `in.jivo.quick`) | Jivo / Google Cloud | `ios/Flutter/Secrets.xcconfig` |
| **`GoogleService-Info.plist`** of the Firebase iOS app `in.jivo.quick` (prod Firebase project) | Firebase console → Project settings → Your apps | `ios/Runner/GoogleService-Info.plist` |
| **APNs key** (.p8) uploaded to Firebase | Apple Developer → Keys | Firebase → Project settings → Cloud Messaging → Apple app |

The two private files are **gitignored** (`ios/.gitignore`). Never commit
them or send them back in a zip. `git status --short` must not list them.

## 2. Get the code and packages

```sh
cd <repo>
for d in packages/jivo_core packages/jivo_api customer_app; do
  (cd "$d" && flutter pub get --enforce-lockfile)
done
```

Never run `flutter pub upgrade`: versions are pinned and shared with the rider app.

## 3. Put the private files in place

```sh
cd customer_app
cp /path/to/GoogleService-Info.plist ios/Runner/GoogleService-Info.plist
cat > ios/Flutter/Secrets.xcconfig <<'EOF'
MAPS_API_KEY_IOS = PASTE_THE_IOS_MAPS_KEY
DEVELOPMENT_TEAM = PASTE_THE_TEAM_ID
EOF
git status --short    # neither file may show up
```

- `Secrets.xcconfig` is included (optionally, `#include?`) at the end of
  `ios/Flutter/Debug.xcconfig` and `Release.xcconfig` (Profile uses Release).
  `Info.plist` passes `MAPS_API_KEY_IOS` on as `GMSApiKey`, and
  `AppDelegate.swift` hands it to Google Maps at launch.
- `DEVELOPMENT_TEAM` is optional: without it, pick the team once in Xcode
  (step 4). Putting it here keeps the team out of `project.pbxproj`.
- The older `tool/setup_google_maps_ios.sh --write` (writes the gitignored
  `ios/Flutter/MapsKey.xcconfig`) still works; `Secrets.xcconfig` wins if both exist.
- The **"Copy Firebase Config"** build phase of the Runner target copies
  `ios/Runner/GoogleService-Info.plist` into the app. It stops the build if the
  file is not valid or is for another bundle id. You do **not** add the file
  in Xcode.

### Without the private files

The app still builds and runs, it just loses the feature:

- **No Maps key:** the address picker uses current location / manual entry,
  tracking shows the route sketch. No crash.
- **No `GoogleService-Info.plist`:** the build prints a warning ("push
  notifications OFF"); `Firebase.initializeApp()` fails in Dart and the app
  runs with push off. No crash. **Do not ship a store build like this.**

## 4. Signing (once)

```sh
(cd ios && pod install)
open ios/Runner.xcworkspace          # the .xcworkspace, never Runner.xcodeproj
```

Runner target → **Signing & Capabilities**:

- "Automatically manage signing" on, Team = Jivo, Bundle Identifier `in.jivo.quick`.
- Capabilities already in the project (keep them): **Push Notifications**
  (`Runner.entitlements` = `production` for Release/Profile,
  `RunnerDebug.entitlements` = `development` for Debug) and **Background
  Modes → Remote notifications** (`Info.plist`).
- In the Apple Developer account the App ID `in.jivo.quick` must have **Push
  Notifications** enabled (automatic signing usually does this; check it).

If Xcode writes `DEVELOPMENT_TEAM` into `project.pbxproj`, that change is fine
to keep or to discard (when the team is in `Secrets.xcconfig`).

## 5. Build the store file

```sh
cd customer_app
flutter build ipa -t lib/main_prod.dart \
  --dart-define=API_BASE_URL=https://quick.jivo.in
# optional, smaller and harder to reverse:
#   --obfuscate --split-debug-info=build/symbols   (keep build/symbols safe)
# output: build/ios/ipa/*.ipa
```

- **No `--flavor`.** iOS has only the `Runner` scheme; `main_prod.dart` selects prod.
- **Version** comes from `pubspec.yaml` (`version: 1.1.2+22` → version 1.1.2,
  build 22). App Store Connect refuses a build number it has already seen:
  raise the `+N` in `pubspec.yaml` (or pass `--build-number`).
- Upload with the **Transporter** app (or Xcode Organizer), then TestFlight.
- Before uploading, test on a real iPhone:
  `flutter run --release -t lib/main_prod.dart --dart-define=API_BASE_URL=https://quick.jivo.in`

## 6. What is configured in the project

| Thing | Value / file |
|---|---|
| Bundle id | `in.jivo.quick` (`project.pbxproj`, all configurations) |
| Display name | `Jivo Quick` (`CFBundleDisplayName`, `CFBundleName`) |
| Version | `$(FLUTTER_BUILD_NAME)` / `$(FLUTTER_BUILD_NUMBER)` from `pubspec.yaml` |
| Deployment target | iOS **15.0** (`IPHONEOS_DEPLOYMENT_TARGET`, `ios/Podfile`). Needed by Firebase 12 (firebase_core 5.2.0 / firebase_messaging 17.1.0), image_picker_ios; google_maps_flutter_ios needs 14.0 |
| Devices | iPhone only, portrait |
| Dependencies | Swift Package Manager for most plugins; CocoaPods (`ios/Podfile`) for the ones without SPM support (e.g. google_maps_flutter_ios). Commit `Podfile.lock` after the first `pod install` |
| Usage strings | location when in use (delivery point), camera + photo library (support ticket photo). No "always" location, no microphone, no tracking |
| Encryption | `ITSAppUsesNonExemptEncryption = false` (HTTPS only, no own crypto) |
| Push | `aps-environment` entitlements, `UIBackgroundModes = remote-notification`, `AppDelegate` sets the notification-centre delegate for foreground notifications |
| Razorpay UPI | `LSApplicationQueriesSchemes` lists the UPI apps (GPay `tez`, PhonePe, Paytm, CRED, BHIM, ...) so Razorpay can offer them |
| Privacy manifest | `Runner/PrivacyInfo.xcprivacy` (plugins ship their own) |

## 7. Check on the first Mac build

These could not be run on Windows. Report back any failure:

1. `pod install` succeeds with `platform :ios, '15.0'`; commit `ios/Podfile.lock`.
2. `flutter build ipa ...` (step 5) succeeds; the build log shows
   "Copied Runner/GoogleService-Info.plist (in.jivo.quick)".
3. On an iPhone: the home-screen name is "Jivo Quick"; the location prompt
   appears in the address picker; the map shows (with the key).
4. Push: after login, allow notifications; send a test message from Firebase
   → Cloud Messaging to the app. It shows in the background and, while the
   app is open, as a banner; tapping it opens the right screen.
5. Razorpay: checkout opens; with a UPI app installed it is offered.
6. Support ticket: camera and photo picker open with their prompts.
7. App Store Connect accepts the upload with no missing-purpose-string or
   entitlement warnings (watch the email after processing).

## 8. Troubleshooting

- **"No profiles for 'in.jivo.quick'"**: no team chosen (step 4 or
  `DEVELOPMENT_TEAM`), or the App ID is not registered in the Apple account.
- **Entitlement `aps-environment` mismatch**: Push Notifications is not enabled
  on the App ID; enable it, then in Xcode click "Try Again" under signing.
- **"No such module 'GoogleMaps'"**: Xcode opened `Runner.xcodeproj`, or
  `pod install` was not run. Use `Runner.xcworkspace`.
- **`pod install` complains about the iOS version**: keep
  `platform :ios, '15.0'` in `ios/Podfile`, run `pod repo update`, retry.
- **Build error about `GoogleService-Info.plist` bundle id**: the file belongs
  to another Firebase app; download the one for `in.jivo.quick`.
- **Blank map**: the key is missing, wrong, or its iOS restriction does not
  list `in.jivo.quick`.
- **Login fails**: `--dart-define=API_BASE_URL=https://quick.jivo.in` was not passed.
