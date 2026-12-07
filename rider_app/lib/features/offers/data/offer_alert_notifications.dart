import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../../../shared/platform/device_channel.dart';

/// The high-priority "new order offer" notification channel (04 §2.4):
/// max importance (heads-up), sound on the alarm stream, vibration, shown on
/// the lock screen. No full-screen intent: Play restricts
/// USE_FULL_SCREEN_INTENT to calling and alarm apps (2026-11-28). A tap
/// opens the offer screen (over the lock screen, see MainActivity).
///
/// Rung by the in-app offer flow (socket or polling) and, while the app is
/// not running, by the FCM background handler for a data-only `offer.new`
/// (`push_background.dart`, D-19). The dev debug screen shows a test offer.
class OfferAlertNotifications {
  OfferAlertNotifications({
    FlutterLocalNotificationsPlugin? plugin,
    this._device = const DeviceChannel(),
  }) : _plugin = plugin ?? FlutterLocalNotificationsPlugin();

  /// Channel settings (importance, sound, vibration) cannot be changed after
  /// the channel is created on a device. Bump the suffix to change them.
  static const channelId = 'offer_alerts_v1';

  /// `MainActivity` shows over the lock screen only for this payload prefix.
  static const payloadPrefix = 'offer:';
  static const testPayload = '${payloadPrefix}test';
  static const testNotificationId = 9001;

  /// Offers expire after 30 s (04 §2.4). The real offer uses the server's
  /// `expires_at` instead (the background alarm has none: it uses this).
  static const offerTimeout = Duration(seconds: 30);

  static const _smallIcon = 'ic_stat_rider';

  final FlutterLocalNotificationsPlugin _plugin;
  final DeviceChannel _device;

  static bool isOfferPayload(String? payload) =>
      payload != null && payload.startsWith(payloadPrefix);

  /// Creates the channel and registers [onOfferSelected] for taps and
  /// launches while the app is running.
  ///
  /// The plugin has one tap callback per process, so this is also where
  /// taps on the other local notifications arrive: foreground push
  /// notifications (FCM, D-19) go to [onOtherSelected].
  ///
  /// Returns the payload of the notification that started the app process
  /// (an offer alert's `offer:...`, or a push notification's), otherwise
  /// null.
  Future<String?> initialize({
    required String channelName,
    required String channelDescription,
    required void Function(String payload) onOfferSelected,
    void Function(String payload)? onOtherSelected,
  }) async {
    await _plugin.initialize(
      settings: const InitializationSettings(
        android: AndroidInitializationSettings(_smallIcon),
        // The permissions gate asks for notifications (04 §2.1), never this
        // plugin at start-up.
        iOS: DarwinInitializationSettings(
          requestAlertPermission: false,
          requestBadgePermission: false,
          requestSoundPermission: false,
        ),
      ),
      onDidReceiveNotificationResponse: (response) {
        final payload = response.payload;
        if (payload == null) return;
        if (isOfferPayload(payload)) {
          onOfferSelected(payload);
        } else {
          onOtherSelected?.call(payload);
        }
      },
    );

    final android = _plugin
        .resolvePlatformSpecificImplementation<
          AndroidFlutterLocalNotificationsPlugin
        >();
    await android?.createNotificationChannel(
      AndroidNotificationChannel(
        channelId,
        channelName,
        description: channelDescription,
        importance: Importance.max,
        vibrationPattern: _vibration,
        // Alarm stream: rings at alarm volume, also when the ringer is on
        // vibrate. A custom loud ringtone (res/raw) is a P5 item.
        audioAttributesUsage: AudioAttributesUsage.alarm,
      ),
    );

    final launch = await _plugin.getNotificationAppLaunchDetails();
    final payload = launch?.notificationResponse?.payload;
    return (launch?.didNotificationLaunchApp ?? false) ? payload : null;
  }

  /// Shows a fake offer through the real channel, to prove the alert
  /// path. Dev flavor only.
  Future<void> showTestOffer({
    required String title,
    required String body,
    required String channelName,
  }) => _plugin.show(
    id: testNotificationId,
    title: title,
    body: body,
    payload: testPayload,
    notificationDetails: NotificationDetails(
      android: AndroidNotificationDetails(
        channelId,
        channelName,
        importance: Importance.max,
        priority: Priority.max,
        // Matches the alarm audio stream. Open question for P5: alarm vs
        // call category (DND behaviour differs).
        category: AndroidNotificationCategory.alarm,
        visibility: NotificationVisibility.public,
        vibrationPattern: _vibration,
        audioAttributesUsage: AudioAttributesUsage.alarm,
        timeoutAfter: offerTimeout.inMilliseconds,
        // FLAG_INSISTENT: repeat sound and vibration until the rider acts.
        additionalFlags: Int32List.fromList(const [4]),
      ),
      iOS: _darwinOffer,
    ),
  );

  /// The real offer alert: same channel and flags as [showTestOffer], with
  /// the offer's own payload (`offer:<id>`) and a timeout matching the time
  /// the offer has left.
  Future<void> showOffer({
    required int offerId,
    required String title,
    required String body,
    required String channelName,
    required Duration timeout,
  }) => _plugin.show(
    id: offerNotificationId,
    title: title,
    body: body,
    payload: '$payloadPrefix$offerId',
    notificationDetails: NotificationDetails(
      android: AndroidNotificationDetails(
        channelId,
        channelName,
        importance: Importance.max,
        priority: Priority.max,
        category: AndroidNotificationCategory.alarm,
        visibility: NotificationVisibility.public,
        vibrationPattern: _vibration,
        audioAttributesUsage: AudioAttributesUsage.alarm,
        timeoutAfter: timeout.inMilliseconds.clamp(1000, 60000),
        additionalFlags: Int32List.fromList(const [4]),
      ),
      iOS: _darwinOffer,
    ),
  );

  /// The notification id of real offers (one offer at a time).
  static const offerNotificationId = 9002;

  /// Removes the real offer's notification only (its sound stops with it).
  /// The app keeps showing over the lock screen: the offer screen is open.
  Future<void> cancelOffer() => _plugin.cancel(id: offerNotificationId);

  /// Removes the alert and stops showing the app over the lock screen.
  Future<void> dismiss({int id = testNotificationId}) async {
    await _plugin.cancel(id: id);
    try {
      await _device.releaseLockScreen();
    } on Object catch (error) {
      debugPrint('OfferAlertNotifications: releaseLockScreen failed: $error');
    }
  }

  static final _vibration = Int64List.fromList(const [0, 800, 400, 800]);

  /// iOS: banner and sound also while the app is in front. Time-sensitive
  /// would need an extra entitlement, so the default level is used.
  static const _darwinOffer = DarwinNotificationDetails(
    presentAlert: true,
    presentBanner: true,
    presentList: true,
    presentSound: true,
  );
}
