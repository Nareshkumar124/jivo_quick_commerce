import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../app/providers.dart';
import '../../../app/repositories.dart';
import '../../checkout/domain/idempotency_key.dart';
import '../../location/presentation/delivery_controller.dart';
import '../data/app_event_sink.dart';
import '../data/event_tracker.dart';
import '../domain/funnel_event.dart';

/// Where app usage events go: the API, or the debug log with `FAKE_API`.
final appEventSinkProvider = Provider<AppEventSink>((ref) {
  if (isFakeApi(ref)) return const LogAppEventSink();
  final flags = ref.watch(appFlagsProvider);
  final session = ref.watch(sessionProvider);
  String? deviceId;
  return ApiAppEventSink(
    ref.watch(jivoApiProvider),
    deviceId: () => deviceId ??= flags.analyticsDeviceId(newIdempotencyKey),
    accessToken: () => session.accessToken,
  );
});

/// The app usage event tracker (`06 §2.7a`), one per app run.
///
/// Built without touching any other provider: the sink and the store are
/// looked up only when needed, and a failure there only drops events.
final eventTrackerProvider = Provider<EventTracker>((ref) {
  final tracker = EventTracker(
    send: (events, {storeId}) =>
        ref.read(appEventSinkProvider).send(events, storeId: storeId),
    // Only once the delivery state exists: logging must never build it.
    storeId: () => ref.exists(deliveryProvider)
        ? ref.read(currentStoreIdProvider)
        : null,
    newId: newIdempotencyKey,
  );
  ref.onDispose(tracker.dispose);
  return tracker;
});

/// Logs [event] from a controller. Never throws: analytics must not break
/// a flow.
void trackEvent(Ref ref, FunnelEvent event, [Map<String, Object?>? props]) {
  if (!ref.mounted) return;
  try {
    ref.read(eventTrackerProvider).track(event, props);
  } catch (_) {
    // Analytics only.
  }
}

/// Logs [event] from a widget. Never throws.
void trackWidgetEvent(
  WidgetRef ref,
  FunnelEvent event, [
  Map<String, Object?>? props,
]) {
  try {
    ref.read(eventTrackerProvider).track(event, props);
  } catch (_) {
    // Analytics only.
  }
}

/// Sends queued events now (e.g. right after an order). Never throws.
void flushEvents(Ref ref) {
  if (!ref.mounted) return;
  try {
    ref.read(eventTrackerProvider).flush().ignore();
  } catch (_) {
    // Analytics only.
  }
}

/// `app_open` once per run, plus the background flush and new sessions
/// after 30 minutes away. Watched by the app widget.
final funnelLifecycleProvider = Provider<void>((ref) {
  final tracker = ref.watch(eventTrackerProvider);
  tracker.track(FunnelEvent.appOpen);
  final listener = AppLifecycleListener(
    onStateChange: (state) {
      switch (state) {
        case AppLifecycleState.paused ||
            AppLifecycleState.hidden ||
            AppLifecycleState.detached:
          tracker.onBackground();
        case AppLifecycleState.resumed:
          tracker.onForeground();
        case AppLifecycleState.inactive:
          break;
      }
    },
  );
  ref.onDispose(listener.dispose);
});

/// The funnel event for a route name, when the route is a funnel step.
/// Screens that need ids (category, product) log their own event.
FunnelEvent? funnelEventForRoute(String name) => switch (name) {
  'login' => FunnelEvent.loginView,
  'location' => FunnelEvent.locationView,
  'home' => FunnelEvent.homeView,
  'cart' => FunnelEvent.cartView,
  'checkout' => FunnelEvent.checkoutView,
  'address_new' || 'address_edit' => FunnelEvent.addressFormView,
  _ => null,
};

/// Logs `screen_view` (with the route name as `screen`) for every named
/// page that becomes visible, plus the funnel step for that route
/// ([funnelEventForRoute]). Closing a dialog or sheet logs nothing.
class FunnelNavigatorObserver extends NavigatorObserver {
  FunnelNavigatorObserver(this._track);

  final void Function(FunnelEvent event, Map<String, Object?>? props) _track;

  void _report(Route<dynamic>? route) {
    final name = route?.settings.name;
    if (route is! PageRoute || name == null || name.isEmpty) return;
    _track(FunnelEvent.screenView, {'screen': name});
    final step = funnelEventForRoute(name);
    if (step != null) _track(step, null);
  }

  @override
  void didPush(Route<dynamic> route, Route<dynamic>? previousRoute) =>
      _report(route);

  @override
  void didReplace({Route<dynamic>? newRoute, Route<dynamic>? oldRoute}) =>
      _report(newRoute);

  @override
  void didPop(Route<dynamic> route, Route<dynamic>? previousRoute) {
    // Back from a page shows the page below; a sheet or dialog closing
    // doesn't count as a new view.
    if (route is PageRoute) _report(previousRoute);
  }
}

/// A [FunnelNavigatorObserver] logging through [ref]'s tracker.
FunnelNavigatorObserver funnelObserver(Ref ref) =>
    FunnelNavigatorObserver((event, props) => trackEvent(ref, event, props));
