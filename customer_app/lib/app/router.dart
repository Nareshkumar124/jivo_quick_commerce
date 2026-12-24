import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../features/analytics/presentation/funnel_tracking.dart';
import '../features/auth/domain/auth_models.dart';
import '../features/profile/presentation/contact_verify_screen.dart';
import '../features/addresses/data/device_location.dart';
import '../features/addresses/presentation/address_screens.dart';
import '../features/auth/presentation/auth_flow.dart';
import '../features/auth/presentation/complete_profile_screen.dart';
import '../features/auth/presentation/login_screen.dart';
import '../features/auth/presentation/otp_screen.dart';
import '../features/catalog/presentation/categories_screen.dart';
import '../features/catalog/presentation/collection_screen.dart';
import '../features/catalog/presentation/product_detail_screen.dart';
import '../features/catalog/presentation/product_list_screen.dart';
import '../features/cart/presentation/cart_screen.dart';
import '../features/checkout/presentation/checkout_screen.dart';
import '../features/checkout/presentation/order_success_screen.dart';
import '../features/checkout/presentation/payment_failed_screen.dart';
import '../features/cms/presentation/cms_page_screen.dart';
import '../features/home/presentation/home_screen.dart';
import '../features/launch/presentation/app_control_screens.dart';
import '../features/launch/presentation/onboarding_screen.dart';
import '../features/launch/presentation/splash_screen.dart';
import '../features/location/presentation/location_flow.dart';
import '../features/location/presentation/location_screen.dart';
import '../features/location/domain/delivery_location.dart';
import '../features/location/presentation/map_picker_screen.dart';
import '../features/location/presentation/not_serviceable_screen.dart';
import '../features/orders/domain/order.dart';
import '../features/notifications/presentation/inbox_screen.dart';
import '../features/orders/presentation/order_again_screen.dart';
import '../features/orders/presentation/order_detail_screen.dart';
import '../features/orders/presentation/orders_screen.dart';
import '../features/profile/presentation/account_screens.dart';
import '../features/rating/presentation/rate_order_screen.dart';
import '../features/referral/domain/referral_link.dart';
import '../features/referral/presentation/referral_link_controller.dart';
import '../features/referral/presentation/referral_screen.dart';
import '../features/rewards/presentation/rewards_screen.dart';
import '../features/catalog/presentation/all_products_screen.dart';
import '../features/search/presentation/search_screen.dart';
import '../features/support/presentation/help_screen.dart';
import '../features/support/presentation/ticket_screens.dart';
import '../features/tracking/presentation/tracking_screen.dart';
import 'app_shell.dart';
import 'launch_state.dart';
import 'providers.dart';
import 'redirect.dart';
import 'repositories.dart';

/// App routes. Each has a `name` (reported as the analytics screen view
/// and as the `screen_view` app usage event, `06 §2.7a`).
/// Redirects follow the session, app-control and launch state; see
/// [resolveRedirect].
final routerProvider = Provider<GoRouter>((ref) {
  final session = ref.watch(sessionProvider);
  final signals = ref.watch(appControlProvider);
  final launch = ref.watch(launchStateProvider);

  GoRoute route(
    String path,
    String name,
    Widget Function(GoRouterState state) build,
  ) => GoRoute(
    path: path,
    name: name,
    builder: (context, state) => build(state),
  );

  final analytics = ref.watch(analyticsProvider);
  final rootNavigatorKey = ref.watch(rootNavigatorKeyProvider);
  StatefulShellBranch tab(
    String path,
    String name,
    Widget screen, {
    List<RouteBase> routes = const [],
  }) => StatefulShellBranch(
    observers: [AnalyticsNavigatorObserver(analytics), funnelObserver(ref)],
    routes: [
      GoRoute(
        path: path,
        name: name,
        builder: (context, state) => screen,
        routes: routes,
      ),
    ],
  );

  final router = GoRouter(
    navigatorKey: rootNavigatorKey,
    initialLocation: Routes.splash,
    refreshListenable: Listenable.merge([session, signals, launch]),
    observers: [AnalyticsNavigatorObserver(analytics), funnelObserver(ref)],
    redirect: (context, state) {
      // A referral link (`https://<site>/r/<CODE>`, App Links / Universal
      // Links): keep the friend's code for after sign-in, then go on as if
      // Home was opened (the `/r/:code` route below sends there).
      final referralCode = referralCodeFromLink(state.uri);
      if (referralCode != null) {
        // After this navigation: never a provider change mid-build.
        Future.microtask(
          () => ref
              .read(pendingReferralCodeProvider.notifier)
              .capture(referralCode),
        );
      }
      return resolveRedirect(
        location: state.matchedLocation,
        control: signals.current,
        session: session.status,
        ready: launch.ready,
        onboardingSeen: launch.onboardingSeen,
        profileComplete: launch.profileComplete,
        hasOtpChallenge: ref.read(authFlowProvider).challenge != null,
      );
    },
    routes: [
      route(Routes.splash, 'splash', (_) => const SplashScreen()),
      route(Routes.onboarding, 'onboarding', (_) => const OnboardingScreen()),
      route(
        Routes.updateRequired,
        'update_required',
        (_) => const ForceUpdateScreen(),
      ),
      route(
        Routes.maintenance,
        'maintenance',
        (_) => const MaintenanceScreen(),
      ),
      route(Routes.login, 'login', (_) => const LoginScreen()),
      route(Routes.otp, 'otp', (_) => const OtpScreen()),
      route(
        Routes.completeProfile,
        'complete_profile',
        (_) => const CompleteProfileScreen(),
      ),
      // The bottom tabs (`03 §1`). Other screens are pushed over them.
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => AppShell(shell: shell),
        branches: [
          // Cart and checkout sit on the root navigator (no bottom tabs),
          // under Home so that `go` to them keeps Home behind them.
          tab(
            Routes.home,
            'home',
            const HomeScreen(),
            routes: [
              GoRoute(
                path: 'cart',
                name: 'cart',
                parentNavigatorKey: rootNavigatorKey,
                builder: (context, state) => const CartScreen(),
                routes: [
                  GoRoute(
                    path: 'checkout',
                    name: 'checkout',
                    parentNavigatorKey: rootNavigatorKey,
                    builder: (context, state) => const CheckoutScreen(),
                  ),
                ],
              ),
              // "Order again" left the bottom bar (user, 2026-12-02): pushed
              // over Home, so it has a back button even when opened by `go`.
              GoRoute(
                path: 'order-again',
                name: 'order_again',
                parentNavigatorKey: rootNavigatorKey,
                builder: (context, state) => const OrderAgainScreen(),
              ),
            ],
          ),
          tab(Routes.categories, 'categories', const CategoriesScreen()),
          tab(Routes.account, 'account', const AccountScreen()),
        ],
      ),
      // Referral links (`/r/<CODE>`): the code was kept by the redirect
      // above; the app opens Home.
      GoRoute(path: '/r/:code', redirect: (context, state) => Routes.home),
      // The old tab path, kept so existing links still open the screen.
      GoRoute(
        path: Routes.legacyOrderAgain,
        redirect: (context, state) => Routes.orderAgain,
      ),
      route(
        '/category/:slug',
        'product_list',
        (state) => ProductListScreen(
          slug: state.pathParameters['slug']!,
          sub: state.uri.queryParameters['sub'],
        ),
      ),
      route(
        '/product/:slug',
        'product_detail',
        (state) => ProductDetailScreen(slug: state.pathParameters['slug']!),
      ),
      route(
        '/collection/:slug',
        'collection',
        (state) => CollectionScreen(slug: state.pathParameters['slug']!),
      ),
      route(
        '/orders/:id',
        'order_detail',
        (state) => OrderDetailScreen(
          orderId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
        ),
      ),
      route(
        '/orders/:id/track',
        'order_tracking',
        (state) => TrackingScreen(
          orderId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
        ),
      ),
      route(
        '/orders/:id/rate',
        'rate_order',
        (state) => RateOrderScreen(
          orderId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
          initialStars: int.tryParse(state.uri.queryParameters['stars'] ?? ''),
        ),
      ),
      route(Routes.orders, 'orders', (_) => const OrdersScreen()),
      route(Routes.help, 'help', (_) => const HelpScreen()),
      route(Routes.tickets, 'tickets', (_) => const TicketListScreen()),
      route(
        '/account/help/new',
        'ticket_new',
        (state) => NewTicketScreen(
          orderId: int.tryParse(state.uri.queryParameters['order'] ?? ''),
        ),
      ),
      route(
        '/account/help/tickets/:id',
        'ticket_detail',
        (state) => TicketDetailScreen(
          ticketId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
        ),
      ),
      route(
        '/pages/:slug',
        'cms_page',
        (state) => CmsPageScreen(slug: state.pathParameters['slug']!),
      ),
      route(Routes.notifications, 'notifications', (_) => const InboxScreen()),
      route(
        '/orders/:id/success',
        'order_success',
        (state) => OrderSuccessScreen(
          orderId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
          order: state.extra is PlacedOrder
              ? state.extra! as PlacedOrder
              : null,
        ),
      ),
      route(
        '/orders/:id/payment',
        'payment_failed',
        (state) => PaymentFailedScreen(
          orderId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
          args: state.extra is PaymentFailedArgs
              ? state.extra! as PaymentFailedArgs
              : null,
        ),
      ),
      route(Routes.search, 'search', (_) => const SearchScreen()),
      route(
        Routes.allProducts,
        'all_products',
        (_) => const AllProductsScreen(),
      ),
      route(Routes.location, 'location', (_) => const LocationScreen()),
      route(
        Routes.mapPicker,
        'map_picker',
        (state) => switch (state.extra) {
          final MapPickerArgs args => MapPickerScreen(
            initial: args.initial,
            fromAddressForm: args.fromAddressForm,
          ),
          final extra => MapPickerScreen(initial: extra as GeoPoint?),
        },
      ),
      route(
        Routes.notServiceable,
        'not_serviceable',
        (state) =>
            NotServiceableScreen(args: state.extra as NotServiceableArgs?),
      ),
      route(
        Routes.editProfile,
        'edit_profile',
        (_) => const EditProfileScreen(),
      ),
      route(Routes.addresses, 'addresses', (_) => const AddressListScreen()),
      route(
        Routes.newAddress,
        'address_new',
        // "Save this location" carries the chosen pin over (CA-07).
        (state) => AddressFormScreen(initial: state.extra as DeliveryLocation?),
      ),
      route(
        '${Routes.addresses}/:id',
        'address_edit',
        (state) => AddressFormScreen(
          addressId: int.tryParse(state.pathParameters['id'] ?? ''),
        ),
      ),
      route(
        Routes.deleteAccount,
        'delete_account',
        (_) => const DeleteAccountScreen(),
      ),
      route(
        Routes.addPhone,
        'add_phone',
        (_) => const ContactVerifyScreen(kind: LoginMethod.phone),
      ),
      route(
        Routes.addEmail,
        'add_email',
        (state) => ContactVerifyScreen(
          kind: LoginMethod.email,
          initial: state.extra as String?,
        ),
      ),
      route(Routes.referral, 'referral', (_) => const ReferralScreen()),
      // Rewards (was My coupons, ADR 0002): same path and name.
      route(Routes.myCoupons, 'my_coupons', (_) => const RewardsScreen()),
    ],
  );
  ref.onDispose(router.dispose);
  return router;
});
