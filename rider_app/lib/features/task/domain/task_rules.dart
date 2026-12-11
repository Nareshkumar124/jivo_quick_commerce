import 'package:jivo_core/jivo_core.dart';

import 'rider_task.dart';
import 'task_status.dart';

/// At most 15 rupee digits (far above any order), so `int.parse` can never
/// overflow on a malformed server value; longer is "not a money amount".
final _moneyPattern = RegExp(r'^(-)?(\d{1,15})(?:\.(\d{1,2}))?$');

/// Shown in place of an amount the server sent malformed (home spec §9).
const missingAmountText = '–';

/// Formats an API money string for display with jivo_core's shared
/// `formatRupeeAmount` (03 §4, UX audits RD-02 and RA-20), for amounts the
/// API always sends (records, payouts, ledger). A malformed value is shown
/// as "–", never as sent and never as a bare "₹". Where a missing amount
/// must block an action (the COD step), call `formatRupeeAmount` directly
/// and handle its null.
String formatRupees(String amount) =>
    formatRupeeAmount(amount) ?? missingAmountText;

/// Whether two API money strings are the same amount (`"20"` and
/// `"20.00"`). A comparison of server values for display, not arithmetic.
/// False when either is malformed.
bool isSameAmount(String a, String b) {
  final left = _moneyPattern.firstMatch(a.trim());
  final right = _moneyPattern.firstMatch(b.trim());
  if (left == null || right == null) return false;
  String normalised(RegExpMatch m) =>
      '${m.group(1) ?? ''}${int.parse(m.group(2)!)}.'
      '${(m.group(3) ?? '0').padRight(2, '0')}';
  return normalised(left) == normalised(right);
}

// ------------------------------------------------------------ collection

/// What the rider collects at the door, decided from the server's payment
/// fields only (agent rules 5 and 6).
enum Collection {
  /// Prepaid: nothing to collect.
  nothing,

  /// A staff "pay later" order (`pay_later`): nothing to collect, and the
  /// screens say so plainly ("Pay later — don't collect cash").
  payLater,

  /// COD with a usable amount: cash (confirmed) or a server-paid UPI QR.
  cash,

  /// A payment type this version does not know, a COD order without a
  /// usable amount, or COD marked pay later: never delivered as prepaid.
  /// "Check with support before delivering"; `deliver` is blocked.
  checkWithSupport;

  /// Nothing is collected: the OTP alone completes the delivery.
  bool get collectsNothing => this == nothing || this == payLater;
}

/// Every COD / collection decision in one place, so the offer, the task
/// steps, home and the `deliver` guard can never disagree. Pure: no
/// Flutter, no state.
abstract final class CodRules {
  /// What to collect for an order with these server fields.
  static Collection collection({
    required PaymentType type,
    required bool payLater,
    required String? codAmount,
  }) => switch (type) {
    PaymentType.unknown => Collection.checkWithSupport,
    PaymentType.cod when payLater => Collection.checkWithSupport,
    PaymentType.cod when formatRupeeAmount(codAmount) == null =>
      Collection.checkWithSupport,
    PaymentType.cod => Collection.cash,
    PaymentType.prepaid when payLater => Collection.payLater,
    PaymentType.prepaid => Collection.nothing,
  };

  static Collection forTask(RiderTask task) => collection(
    type: task.paymentType,
    payLater: task.payLater,
    codAmount: task.codAmountDue,
  );

  /// The COD amount to collect, formatted, or null when a COD task has no
  /// usable amount: then no cash or UPI action may be offered (RD-02).
  static String? amountText(RiderTask task) =>
      task.isCod ? formatRupeeAmount(task.codAmountDue) : null;

  /// The amount offered before the store changed the order, formatted,
  /// when it differs from the amount due now (RD-03); else null.
  static String? amountWasText(RiderTask task) {
    final was = task.codAmountChangedFrom;
    final now = task.codAmountDue;
    if (!task.isCod || was == null || now == null) return null;
    if (isSameAmount(was, now)) return null;
    return formatRupeeAmount(was);
  }

  /// After the OTP, a collection step follows (the COD screen, or the
  /// "check with support" block) instead of delivering at once.
  static bool needsCollectionStep(RiderTask task) =>
      !forTask(task).collectsNothing;

  /// Whether `deliver` may be sent for [task] with [collection] (agent
  /// rule 6, T10 guard). The amount sent is always
  /// [RiderTask.codAmountDue] unchanged.
  static CodProblem? validateDeliver(
    RiderTask task,
    CodCollection? collection,
  ) {
    switch (forTask(task)) {
      case Collection.checkWithSupport:
        return CodProblem.checkWithSupport;
      case Collection.nothing || Collection.payLater:
        return collection == null ? null : CodProblem.notCod;
      case Collection.cash:
        break;
    }
    if (collection == null) return CodProblem.collectionMissing;
    return switch (collection.mode) {
      CodMode.cash when !collection.cashConfirmed =>
        CodProblem.cashNotConfirmed,
      CodMode.cash => null,
      CodMode.upi when task.codQr?.status != UpiQrStatus.paid =>
        CodProblem.upiNotPaid,
      CodMode.upi => null,
    };
  }

  /// The `cod` part of `deliver`: sent only for a COD order.
  static ({CodMode? mode, String? amount}) deliverPayload(
    RiderTask task,
    CodCollection? collection,
  ) => task.isCod
      ? (mode: collection?.mode, amount: task.codAmountDue)
      : (mode: null, amount: null);
}

/// See [CodRules.amountText].
String? codAmountText(RiderTask task) => CodRules.amountText(task);

/// See [CodRules.amountWasText].
String? codAmountWasText(RiderTask task) => CodRules.amountWasText(task);

// ------------------------------------------------------------------ COD

/// How the rider collected a COD amount (06 §3 `deliver` `cod.mode`).
enum CodMode {
  cash('cash'),
  upi('upi');

  const CodMode(this.wireValue);

  final String wireValue;
}

/// The rider's COD choice before `deliver`: cash with an explicit
/// confirmation, or UPI confirmed by the server.
class CodCollection {
  const CodCollection.cash({required this.cashConfirmed}) : mode = CodMode.cash;

  const CodCollection.upi() : mode = CodMode.upi, cashConfirmed = false;

  final CodMode mode;

  /// The rider tapped "Cash collected ₹X" and confirmed it.
  final bool cashConfirmed;
}

enum CodProblem {
  /// A COD order needs a collection choice.
  collectionMissing,

  /// Cash: the rider has not confirmed the exact amount.
  cashNotConfirmed,

  /// UPI: the server has not confirmed the payment yet.
  upiNotPaid,

  /// Prepaid orders collect nothing.
  notCod,

  /// Unknown payment type or no usable COD amount ([Collection.checkWithSupport]).
  checkWithSupport,
}

/// See [CodRules.validateDeliver].
CodProblem? validateCodForDeliver(RiderTask task, CodCollection? collection) =>
    CodRules.validateDeliver(task, collection);

// --------------------------------------------------------------- pickup

/// Pickup codes are 4 letters or digits (04 §2.5). Typed codes are
/// upper-cased; ambiguous characters are not mapped, the server decides.
const kPickupCodeLength = 4;

String? normalisePickupCode(String input) {
  final code = input.trim().toUpperCase();
  return RegExp(r'^[A-Z0-9]{4}$').hasMatch(code) ? code : null;
}

/// What a scanned bag QR means for [orderNumber]'s task.
sealed class ScannedPickup {
  const ScannedPickup();
}

/// Send [orderCode] as `order_code` (the server checks it).
class ScannedCode extends ScannedPickup {
  const ScannedCode(this.orderCode);

  final String orderCode;
}

/// The QR is a Jivo bag label, but for another order: no call is made, so a
/// mixed-up bag never uses one of the 5 attempts.
class ScannedOtherOrder extends ScannedPickup {
  const ScannedOtherOrder(this.orderNumber);

  final String orderNumber;
}

/// Not a Jivo bag code at all.
class ScannedUnreadable extends ScannedPickup {
  const ScannedUnreadable();
}

/// The bag label QR is `JQC1:<order_number>:<code>` (api-requests #15); the
/// server accepts the whole payload or the bare 4-character code, case
/// insensitively. A QR for another order is caught on the phone; the code
/// itself is always checked by the server.
ScannedPickup parseScannedPickup(String? raw, {required String orderNumber}) {
  if (raw == null) return const ScannedUnreadable();
  final value = raw.trim();
  final parts = value.split(':');
  if (parts.length == 3 && parts[0].toUpperCase() == 'JQC1') {
    final code = normalisePickupCode(parts[2]);
    if (code == null || parts[1].isEmpty) return const ScannedUnreadable();
    if (parts[1].toUpperCase() != orderNumber.toUpperCase()) {
      return ScannedOtherOrder(parts[1]);
    }
    return ScannedCode('JQC1:${parts[1]}:$code');
  }
  final code = normalisePickupCode(value);
  return code == null ? const ScannedUnreadable() : ScannedCode(code);
}

/// The 4-character code inside a scanned payload, for showing in the field.
String? pickupCodeFromPayload(String orderCode) {
  final parts = orderCode.split(':');
  return normalisePickupCode(parts.length == 3 ? parts[2] : orderCode);
}

/// Wrong order codes allowed before `PICKUP_CODE_LOCKED` (server rule).
const kMaxPickupAttempts = 5;

// ------------------------------------------------------- failed delivery

/// Failed-delivery reasons (04 §2.6; `DeliveryFailReasonEnum`).
enum FailReason {
  notReachable('CUSTOMER_NOT_REACHABLE'),
  refused('CUSTOMER_REFUSED'),
  wrongAddress('WRONG_ADDRESS'),
  other('OTHER');

  const FailReason(this.wireValue);

  final String wireValue;
}

/// "Not reachable" needs call attempts and a 10-minute wait at the drop
/// (04 §2.6, T13). Open questions for Jivo: how many calls, and whether the
/// wait starts at arrival (used here) or at the first call.
const kNotReachableWait = Duration(minutes: 10);
const kMinCallAttempts = 2;

/// Time left before "not reachable" can be chosen, or zero when it can.
/// Uses the server's `not_reachable_after` (else `arrived_customer_at` +
/// 10 min), so a restart does not reset it. Null when the rider has not
/// arrived (not allowed at all). The server still decides (409
/// `WAIT_NOT_ELAPSED`); this only keeps the button honest.
Duration? notReachableWaitLeft(RiderTask task, DateTime now) {
  final arrived = task.arrivedCustomerAt;
  final after = task.notReachableAfter ?? arrived?.add(kNotReachableWait);
  if (after == null) return null;
  final left = after.difference(now.toUtc());
  return left.isNegative ? Duration.zero : left;
}

/// Why a fail reason cannot be submitted yet, or null when it can.
enum FailBlock { notArrived, needsCalls, waitRunning, noteRequired }

FailBlock? failReasonBlock({
  required FailReason reason,
  required RiderTask task,
  required int callAttempts,
  required DateTime now,
  required String note,
}) {
  switch (reason) {
    case FailReason.notReachable:
      final left = notReachableWaitLeft(task, now);
      if (left == null) return FailBlock.notArrived;
      if (callAttempts < kMinCallAttempts) return FailBlock.needsCalls;
      if (left > Duration.zero) return FailBlock.waitRunning;
      return null;
    case FailReason.other:
      return note.trim().isEmpty ? FailBlock.noteRequired : null;
    case FailReason.refused:
    case FailReason.wrongAddress:
      return null;
  }
}

// ------------------------------------------------------- polling fallback

/// How often to ask `GET /rider/tasks/current/` while the app is in the
/// foreground, for changes made by others (store packed, QR paid, store
/// received the return, ops cancelled) when no push or socket arrives.
/// Null: no polling. The intervals follow the contract notes (`cod-qr`:
/// every 3 s while a UPI QR is open).
Duration? taskPollInterval(RiderTask? task) {
  if (task == null || task.status.isTerminal) return null;
  return switch (task.status) {
    TaskStatus.atCustomer when task.codQr?.status == UpiQrStatus.pending =>
      const Duration(seconds: 3),
    TaskStatus.atStore when task.storeProgress == StoreOrderProgress.packing =>
      const Duration(seconds: 5),
    TaskStatus.returning || TaskStatus.failed => const Duration(seconds: 10),
    _ => const Duration(seconds: 15),
  };
}
