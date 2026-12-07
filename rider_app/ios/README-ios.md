# Jivo Rider on iPhone (iOS)

Bundle id `in.jivo.rider`, display name **Jivo Rider**, iOS 15.0 or newer, iPhone only,
portrait. iOS builds are prod only: there are no iOS flavors (only the `Runner` scheme);
`-t lib/main_prod.dart` selects prod. The full Mac setup is in the `mac-ios-setup`
skill (`.claude/skills/mac-ios-setup/SKILL.md`).

## What the Mac user must provide

1. **Apple signing team (required).** Open `rider_app/ios/Runner.xcworkspace` in Xcode →
   Runner target → *Signing & Capabilities* → tick *Automatically manage signing* and pick
   Jivo's team. The App ID `in.jivo.rider` must exist in the Apple Developer account. Keep
   the capabilities the project already declares:
   - *Background Modes*: **Location updates**, **Background fetch**, **Remote notifications**
   - *Push Notifications* (Release builds use `Runner/Runner.entitlements`, `aps-environment`)
2. **Google Maps key (optional).** A *Maps SDK for iOS* key restricted to `in.jivo.rider`.
   Put it in place with either:
   ```bash
   # key in ~/.config/jivo-quick-commerce/google-maps/ios-api-key.txt, or:
   MAPS_API_KEY_IOS=AIza... rider_app/tool/setup_google_maps_ios.sh --write
   ```
   This writes the gitignored `ios/Flutter/MapsKey.xcconfig` (build setting
   `MAPS_API_KEY_IOS`), read by `Debug.xcconfig`/`Release.xcconfig`, exposed in
   `Info.plist` as `GMSApiKey` and handed to Google Maps by `AppDelegate.swift`.
   **Without a key the app still builds and runs**: the task screens show the no-map card
   and navigation opens Google Maps / Apple Maps by link.
3. **Firebase config (optional, for push).** `GoogleService-Info.plist` for the iOS app
   `in.jivo.rider` (not created yet). Copy it to `rider_app/ios/Runner/GoogleService-Info.plist`
   (gitignored). A build phase (*Copy Firebase Config*) puts it in the app when present.
   **Without it the app builds and runs with push off**: offers still arrive over the live
   connection and by polling while the app is open. For push you also need an **APNs key**
   uploaded in Firebase → Project settings → Cloud Messaging → Apple app.

Never commit `MapsKey.xcconfig`, `GoogleService-Info.plist` or signing files.

## Build

```bash
cd rider_app
flutter pub get --enforce-lockfile
(cd ios && pod install)          # Google Maps comes from CocoaPods; the rest via Swift Package Manager
flutter build ipa --release -t lib/main_prod.dart \
  --dart-define=API_BASE_URL=https://quick.jivo.in \
  --obfuscate --split-debug-info=build/symbols
# output: build/ios/ipa/*.ipa
```

Notes:
- The version comes from `pubspec.yaml` (`version: x.y.z+N`).
- `permission_handler` (Swift Package) finds `ios/Runner/Info.plist` by itself when the
  build starts from `rider_app/` (`flutter build`/`flutter run`). If you archive from
  **Xcode.app** instead, first run
  `launchctl setenv PERMISSION_HANDLER_INFO_PLIST "$PWD/ios/Runner/Info.plist"` (from
  `rider_app/`) and clear DerivedData once, or location/notification permissions will
  always read as denied.
- App icon and launch image come from `tool/gen_brand_assets.py --ios-only`.

## How the app behaves on iOS (check on a real iPhone)

- **Going online** needs location *Allow While Using* then *Change to Always Allow*,
  notifications and Location Services on, same gate as Android. There is no battery
  optimisation or OEM auto-start step on iOS.
- **Tracking while online** uses background location updates (blue status-bar pill).
  It stops when the rider goes offline. iOS stops it if the rider force-quits the app
  from the app switcher; it is not restarted automatically.
- **Offer alerts** ring in the app (system alert sound + vibration). With the app in the
  background, the offer notification shows with the default sound (iOS does not allow
  an Android-style looping alarm or showing the app over the lock screen).
