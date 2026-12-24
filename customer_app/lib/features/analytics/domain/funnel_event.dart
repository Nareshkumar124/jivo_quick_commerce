/// The app usage events the server accepts (`06 §2.7a`,
/// `apps.analytics.choices.EventName`). Anything else would be skipped by
/// the server, so the app can only log these.
enum FunnelEvent {
  appOpen('app_open'),
  loginView('login_view'),
  otpRequested('otp_requested'),
  otpVerified('otp_verified'),
  locationView('location_view'),
  serviceabilityOk('serviceability_ok'),
  serviceabilityFail('serviceability_fail'),
  homeView('home_view'),
  categoryView('category_view'),
  productView('product_view'),
  search('search'),
  addToCart('add_to_cart'),
  removeFromCart('remove_from_cart'),
  cartView('cart_view'),
  checkoutView('checkout_view'),
  addressFormView('address_form_view'),
  addressSaved('address_saved'),
  placeOrderTap('place_order_tap'),
  orderPlaced('order_placed'),
  orderFailed('order_failed'),
  paymentStarted('payment_started'),
  paymentFailed('payment_failed'),
  screenView('screen_view');

  const FunnelEvent(this.wire);

  /// The name sent to the server.
  final String wire;
}

/// The only `props` keys the server keeps (`06 §2.7a`).
const funnelPropKeys = {
  'screen',
  'product_id',
  'variant_id',
  'category_id',
  'quantity',
  'query',
  'error_code',
  'order_id',
  'amount',
  'step',
  'reason',
};

/// Longest `query` the server keeps; other strings are cut to
/// [_maxStringLength].
const _maxQueryLength = 60;
const _maxStringLength = 100;

/// 10 or more digits, with spaces, dashes, dots, brackets or `+` between
/// them (a phone number or a long id). The server drops such strings too.
final _longDigitRun = RegExp(r'\d(?:[\s\-.()+]*\d){9,}');

/// something@something (an email).
final _emailLike = RegExp(r'\S@\S');

/// Whether [value] may hold personal data the server would drop anyway:
/// a phone-like digit run, an email, or a NUL character.
bool looksPersonal(String value) =>
    _longDigitRun.hasMatch(value) ||
    _emailLike.hasMatch(value) ||
    value.contains('\u0000');

/// [props] cut down to what the server keeps: whitelisted keys only,
/// scalar values only (ids and quantities stay numbers), strings trimmed
/// and cut, and nothing that looks like a phone number or an email. Null
/// when nothing is left.
Map<String, Object>? sanitizeProps(Map<String, Object?>? props) {
  if (props == null || props.isEmpty) return null;
  final clean = <String, Object>{};
  for (final MapEntry(:key, :value) in props.entries) {
    if (!funnelPropKeys.contains(key)) continue;
    switch (value) {
      case bool():
        clean[key] = value;
      case int():
        clean[key] = value;
      case double() when value.isFinite:
        clean[key] = value;
      case String():
        final text = value.trim();
        if (text.isEmpty || looksPersonal(text)) continue;
        final max = key == 'query' ? _maxQueryLength : _maxStringLength;
        clean[key] = text.length > max ? text.substring(0, max) : text;
      default:
        // Lists, maps, null and anything else: never sent.
        continue;
    }
  }
  return clean.isEmpty ? null : clean;
}

/// One event waiting in the queue.
class QueuedEvent {
  const QueuedEvent({
    required this.event,
    required this.sessionId,
    required this.clientTs,
    this.props,
    this.storeId,
    this.attempts = 0,
  });

  final FunnelEvent event;
  final Map<String, Object>? props;
  final String sessionId;

  /// When it happened on the device (UTC).
  final DateTime clientTs;

  /// The serving store when it happened (sent as `X-Store-Id`).
  final int? storeId;

  /// Failed sends so far.
  final int attempts;

  QueuedEvent retried() => QueuedEvent(
    event: event,
    props: props,
    sessionId: sessionId,
    clientTs: clientTs,
    storeId: storeId,
    attempts: attempts + 1,
  );
}
