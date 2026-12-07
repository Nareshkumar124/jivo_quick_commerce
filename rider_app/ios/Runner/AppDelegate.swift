import AudioToolbox
import Flutter
import GoogleMaps
import UIKit
import UserNotifications
import flutter_foreground_task

/// iOS host of the rider app. Mirrors customer_app's AppDelegate (Google
/// Maps key from the MAPS_API_KEY_IOS build setting) and answers the
/// "in.jivo.rider/device" channel that android/.../MainActivity.kt serves,
/// so the Dart side (lib/shared/platform/device_channel.dart) works the same
/// on both platforms.
@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  private static let deviceChannelName = "in.jivo.rider/device"

  /// The permissions gate reads `sdkInt` only to know whether "Allow all the
  /// time" location and the notification permission are separate runtime
  /// permissions (Android 10 / 13). On iOS both are, so report a value at or
  /// above Android 13 (API 33): the gate then asks for both, as on new
  /// Android phones.
  private static let gateSdkInt = 33

  /// True once a Google Maps key was handed to the SDK (DL-80, T-821).
  private var mapsKeyProvided = false

  /// The in-app offer alert (startOfferRinging / stopOfferRinging).
  private var ringTimer: Timer?
  private var ringStopTimer: Timer?

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    // The key comes from the build setting MAPS_API_KEY_IOS through the
    // Info.plist entry GMSApiKey (ios/Flutter/*.xcconfig, gitignored
    // MapsKey.xcconfig, README-ios.md). It is never in the repo. It must
    // reach the SDK before any map is created, so this runs before super.
    if let key = AppDelegate.mapsApiKey() {
      GMSServices.provideAPIKey(key)
      mapsKeyProvided = true
    }

    // Local notifications (offer alert, push in the foreground) are shown
    // while the app is in front too; the plugins forward to this delegate.
    UNUserNotificationCenter.current().delegate = self as? UNUserNotificationCenterDelegate

    // The location task (flutter_foreground_task) runs in its own Flutter
    // engine; it needs the plugins (geolocator, path_provider, ...) too.
    SwiftFlutterForegroundTaskPlugin.setPluginRegistrantCallback { registry in
      GeneratedPluginRegistrant.register(with: registry)
    }

    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    // The engine is created implicitly by the storyboard's
    // FlutterViewController in the scene (UIScene setup), so its messenger is
    // only available here, not in didFinishLaunching.
    let channel = FlutterMethodChannel(
      name: AppDelegate.deviceChannelName,
      binaryMessenger: engineBridge.applicationRegistrar.messenger()
    )
    channel.setMethodCallHandler { [weak self] call, result in
      guard let self else {
        result(nil)
        return
      }
      self.handleDeviceCall(call, result: result)
    }
  }

  private func handleDeviceCall(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
    switch call.method {
    case "getDeviceInfo":
      result([
        "sdkInt": AppDelegate.gateSdkInt,
        "manufacturer": "Apple",
        "model": UIDevice.current.model,
      ])
    case "isIgnoringBatteryOptimizations":
      // No Android-style battery optimisation on iOS: never show the tip.
      result(true)
    case "openBatteryOptimizationSettings":
      result(false)
    case "hasMapsKey":
      // T-821: a Google map is only created when the build has a key.
      result(mapsKeyProvided)
    case "locationOps":
      // Android app-ops only; the runtime permission decides alone on iOS.
      result(nil)
    case "startOfferRinging":
      startOfferRinging()
      result(nil)
    case "stopOfferRinging":
      stopOfferRinging()
      result(nil)
    case "releaseLockScreen":
      // Android shows the activity over the lock screen for an offer; iOS
      // has no such flag, so there is nothing to release.
      result(nil)
    default:
      result(FlutterMethodNotImplemented)
    }
  }

  /// Plays the system alert sound and vibrates every 2 s until
  /// [stopOfferRinging], at most 60 s (offers expire after 30 s).
  private func startOfferRinging() {
    stopOfferRinging()
    let ring = {
      AudioServicesPlayAlertSound(SystemSoundID(1005))
      AudioServicesPlaySystemSound(kSystemSoundID_Vibrate)
    }
    ring()
    ringTimer = Timer.scheduledTimer(withTimeInterval: 2.0, repeats: true) { _ in ring() }
    ringStopTimer = Timer.scheduledTimer(withTimeInterval: 60.0, repeats: false) { [weak self] _ in
      self?.stopOfferRinging()
    }
  }

  private func stopOfferRinging() {
    ringTimer?.invalidate()
    ringTimer = nil
    ringStopTimer?.invalidate()
    ringStopTimer = nil
  }

  /// The GMSApiKey from Info.plist, or nil when the build had no key (empty,
  /// or an unexpanded `$(...)` if the build setting was missing entirely).
  private static func mapsApiKey() -> String? {
    guard let raw = Bundle.main.object(forInfoDictionaryKey: "GMSApiKey") as? String else {
      return nil
    }
    let key = raw.trimmingCharacters(in: .whitespacesAndNewlines)
    if key.isEmpty || key.hasPrefix("$(") {
      return nil
    }
    return key
  }
}
