import 'package:jivo_core/jivo_core.dart';

/// Route paths.
abstract final class Routes {
  static const splash = '/';
  static const onboarding = '/onboarding';
  static const updateRequired = '/update-required';
  static const maintenance = '/maintenance';
  static const login = '/login';
  static const otp = '/login/otp';
  static const completeProfile = '/complete-profile';
  static const home = '/home';
  static const categories = '/categories';

  /// "Order again", under Home on the root navigator (not a tab since
  /// 2026-12-02): `go` keeps Home behind it, so it has a back button.
  static const orderAgain = '/home/order-again';

  /// The old tab path; the router redirects it to [orderAgain].
  static const legacyOrderAgain = '/order-again';
  static const search = '/search';

  /// Every product as a grid (the cart's "Add more").
  static const allProducts = '/products';
  static const location = '/location';
  static const mapPicker = '/location/map';
  static const notServiceable = '/location/not-serviceable';
  static const account = '/account';
  static const editProfile = '/account/profile';
  static const addresses = '/account/addresses';
  static const newAddress = '/account/addresses/new';
  static const deleteAccount = '/account/delete';

  /// Add a mobile number (`me/phone/*`, SMS OTP). Pops `true` on success.
  static const addPhone = '/account/add-phone';

  /// Add or verify an email (`me/email/*`); `extra` is the email to
  /// pre-fill. Pops `true` on success.
  static const addEmail = '/account/add-email';

  /// Refer & earn: the customer's code, and entering a friend's.
  static const referral = '/account/referral';

  /// Rewards (was "My coupons", ADR 0002): free-carton rewards, coupons and
  /// the rewards history. The path is kept so old links still work.
  static const myCoupons = '/account/coupons';

  /// Under Home, on the root navigator: `go` keeps Home behind them.
  static const cart = '/home/cart';
  static const checkout = '/home/cart/checkout';

  /// The order-placed screen (`03 §2.9`).
  static String orderSuccess(int orderId) => '/orders/$orderId/success';

  /// Payment failed / retry for a `PAYMENT_PENDING` order (`03 §2.9`).
  static String paymentFailed(int orderId) => '/orders/$orderId/payment';

  static String editAddress(int id) => '/account/addresses/$id';

  /// "My orders" (`03 §2.10`).
  static const orders = '/account/orders';

  /// The notification inbox (`03 §2.11`, Phase 6 lookahead).
  static const notifications = '/account/notifications';

  /// Order detail (`03 §2.10`).
  static String order(int orderId) => '/orders/$orderId';

  /// Live tracking (`03 §2.10`, Phase 6 lookahead).
  static String orderTracking(int orderId) => '/orders/$orderId/track';

  /// Product list of a category; [sub] preselects a sub-category.
  static String category(String slug, {String? sub}) => Uri(
    path: '/category/$slug',
    queryParameters: sub == null ? null : {'sub': sub},
  ).toString();

  static String product(String slug) => '/product/$slug';

  static String collection(String slug) => '/collection/$slug';

  /// Rate a delivered order (P7 lookahead).
  /// [stars] preselects the order's stars (tapped on the order detail).
  static String rateOrder(int orderId, {int? stars}) => Uri(
    path: '/orders/$orderId/rate',
    queryParameters: stars == null ? null : {'stars': '$stars'},
  ).toString();

  /// Help & support: FAQs, tickets, call support (P7 lookahead).
  static const help = '/account/help';
  static const tickets = '/account/help/tickets';

  static String ticket(int id) => '/account/help/tickets/$id';

  /// A new ticket, about [orderId] when given.
  static String newTicket({int? orderId}) => Uri(
    path: '/account/help/new',
    queryParameters: orderId == null ? null : {'order': '$orderId'},
  ).toString();

  /// A CMS page (About, Terms, Privacy, Refund policy).
  static String page(String slug) => '/pages/$slug';

  /// Screens that only make sense before the user is in the app.
  static const _entry = {
    splash,
    onboarding,
    login,
    otp,
    completeProfile,
    updateRequired,
    maintenance,
  };
}

/// Where the router must send the user, or null to stay (`03 §1`).
///
/// Order: a force update blocks everything, then maintenance; until start-up
/// finished, the splash; signed out: onboarding (first launch) then login;
/// signed in: complete-profile while the profile is incomplete, otherwise
/// away from the entry screens to home.
String? resolveRedirect({
  required String location,
  required AppControlEvent? control,
  required SessionStatus session,
  required bool ready,
  required bool onboardingSeen,
  required bool? profileComplete,
  required bool hasOtpChallenge,
}) {
  String? go(String target) => location == target ? null : target;

  if (control is AppUpdateRequired) return go(Routes.updateRequired);
  if (control is MaintenanceMode) return go(Routes.maintenance);

  if (!ready || session == SessionStatus.unknown) return go(Routes.splash);

  if (session == SessionStatus.signedOut) {
    if (!onboardingSeen) return go(Routes.onboarding);
    if (location == Routes.otp && hasOtpChallenge) return null;
    // The terms and privacy pages are public, linked from login (CA-05).
    if (location.startsWith('/pages/')) return null;
    return go(Routes.login);
  }

  if (profileComplete == false) return go(Routes.completeProfile);
  if (Routes._entry.contains(location)) return Routes.home;
  return null;
}
