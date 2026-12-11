"""Customer ledger (08 §2.2, owner decisions 2026-12-11, DL-88): saved customers, payments on
staff pay-later orders (partial, full, reversal, refund), the ledger and balances, reports and
the invoice, and the backfill migration. Test case ids P8-TC-LG-nn."""
# ruff: noqa: F811 (fixtures shared with test_manual_orders)

import importlib
from datetime import timedelta
from decimal import Decimal

import pytest
from django.apps import apps as django_apps
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.accounts import roles
from apps.accounts.models import User
from apps.core.exceptions import ApiError
from apps.core.models import AuditLog
from apps.orders import (
    customer_book,
    invoices,
    ledger,
    presenters,
    services,
    staff_payments,
    store_ops,
)
from apps.orders.choices import AppPaymentStatus, PaymentStatus, app_payment_status
from apps.orders.models import AppendOnlyError, Order, OrderPayment, StaffCustomer
from apps.orders.tests.test_manual_orders import (  # noqa: F401 (fixtures)
    PHONE,
    make_staff,
    manager,
    ops,
    place_rider,
    place_self,
    to_packed,
)

pytestmark = pytest.mark.django_db

D = Decimal
TOTAL = D("558.00")  # 2 x Canola 1 L at ₹279, no fees (SELF)


def pay(by, order, amount, method="CASH", **kwargs):
    return staff_payments.record_staff_payment(by, order.pk, amount=amount, method=method, **kwargs)


def fresh(order) -> Order:
    return Order.objects.get(pk=order.pk)


def amount_code(exc) -> str:
    return exc.value.error_dict["amount"][0].code


@pytest.fixture
def pay_later(manager, shop):
    return place_self(manager, shop, mode="PAY_LATER").order


# --------------------------------------------------------------------------- payments


class TestRecordPayment:
    def test_partial_then_full(self, manager, pay_later):
        """P8-TC-LG-01: ₹200 by UPI: PARTIALLY_PAID, received 200, due 358 (the apps still see
        COD_PENDING); then ₹358 by bank transfer: COD_COLLECTED, paid_later_at set, no store
        payment mode (not cash/UPI); one row per payment, audit per payment."""
        first = pay(manager, pay_later, "200", "UPI", reference="UPI123", note="part")
        assert first.created
        order = fresh(pay_later)
        assert (order.payment_status, order.amount_received) == ("PARTIALLY_PAID", D("200.00"))
        assert staff_payments.amount_due(order) == D("358.00")
        assert app_payment_status(order.payment_status) == "COD_PENDING"
        assert presenters.summary_body(order)["payment_status"] == "COD_PENDING"
        assert first.payment.reference == "UPI123"
        assert (first.payment.kind, first.payment.recorded_by) == ("PAYMENT", manager)
        pay(manager, pay_later, D("358.00"), "BANK_TRANSFER", reference="NEFT9")
        order = fresh(pay_later)
        assert (order.payment_status, order.amount_received) == ("COD_COLLECTED", TOTAL)
        assert order.paid_later_at is not None
        assert order.store_payment_mode == ""
        assert staff_payments.amount_due(order) == D("0.00")
        assert OrderPayment.objects.filter(order=order).count() == 2
        assert AuditLog.objects.filter(action="order.payment_record").count() == 2

    def test_last_payment_cash_sets_store_mode(self, manager, pay_later):
        """P8-TC-LG-02: the payment that completes the bill sets `store_payment_mode` when it is
        CASH or UPI."""
        pay(manager, pay_later, "100", "CHEQUE", reference="000123")
        pay(manager, pay_later, "458", "CASH")
        order = fresh(pay_later)
        assert (order.payment_status, order.store_payment_mode) == ("COD_COLLECTED", "CASH")

    def test_overpay_and_bad_amounts_refused(self, manager, pay_later):
        """P8-TC-LG-03: above the due amount: AMOUNT_ABOVE_DUE; 0, negative, 3 decimals,
        floats, booleans and text: AMOUNT_INVALID; once paid: NOTHING_DUE. Nothing written."""
        with pytest.raises(ValidationError) as exc:
            pay(manager, pay_later, "558.01")
        assert amount_code(exc) == staff_payments.AMOUNT_ABOVE_DUE
        arabic_digits = chr(0x665) + chr(0x660)  # Arabic-Indic 50: Decimal() would accept it
        for bad in (
            "0",
            "-5",
            "10.005",
            1.5,
            True,
            "abc",
            None,
            "NaN",
            "1e30",
            "1E+26",
            arabic_digits,
            "+5",
            "Infinity",
        ):
            with pytest.raises(ValidationError) as exc:
                pay(manager, pay_later, bad)
            assert amount_code(exc) == staff_payments.AMOUNT_INVALID
        assert not OrderPayment.objects.exists()
        pay(manager, pay_later, "558")
        with pytest.raises(ValidationError) as exc:
            pay(manager, pay_later, "0.01")
        assert amount_code(exc) == staff_payments.NOTHING_DUE

    def test_rounding_and_decimal(self, manager, pay_later):
        """P8-TC-LG-04: amounts are 2-decimal Decimals: "100.1" is ₹100.10 and the rest is exact."""
        pay(manager, pay_later, "100.1")
        pay(manager, pay_later, 57)
        order = fresh(pay_later)
        assert order.amount_received == D("157.10")
        assert staff_payments.amount_due(order) == D("400.90")
        pay(manager, pay_later, "400.90")
        assert fresh(pay_later).payment_status == "COD_COLLECTED"

    def test_method_and_dates(self, manager, pay_later):
        """P8-TC-LG-05: unknown method refused; paid_at in the future or before the order's day
        refused; a past datetime is kept; today's date means now."""
        with pytest.raises(ValidationError) as exc:
            pay(manager, pay_later, "10", "CARD")
        assert "method" in exc.value.error_dict
        now = timezone.now()
        with pytest.raises(ValidationError) as exc:
            pay(manager, pay_later, "10", paid_at=now + timedelta(hours=1))
        assert "paid_at" in exc.value.error_dict
        with pytest.raises(ValidationError):
            pay(manager, pay_later, "10", paid_at=(now - timedelta(days=3)).date())
        with pytest.raises(ValidationError):
            pay(manager, pay_later, "10", paid_at="yesterday")
        earlier = now - timedelta(minutes=5)
        assert pay(manager, pay_later, "10", paid_at=earlier).payment.paid_at == earlier
        today = timezone.localdate(now, staff_payments._ist())
        assert pay(manager, pay_later, "10", paid_at=today).payment.paid_at >= now

    def test_not_pay_later(self, manager, shop):
        """P8-TC-LG-06: a normal staff order (paid at the counter) takes no recorded payment."""
        order = place_self(manager, shop).order
        with pytest.raises(ApiError) as exc:
            pay(manager, order, "10")
        assert exc.value.error_code == "INVALID_STATE_TRANSITION"

    def test_double_submit_is_idempotent(self, manager, pay_later):
        """P8-TC-LG-07: the same client token returns the first payment (created=False); the
        same token with another amount is refused."""
        first = pay(manager, pay_later, "100", client_token="form-1")
        again = pay(manager, pay_later, "100", client_token="form-1")
        assert (again.created, again.payment.pk) == (False, first.payment.pk)
        assert fresh(pay_later).amount_received == D("100.00")
        with pytest.raises(ValidationError):
            pay(manager, pay_later, "150", client_token="form-1")
        assert OrderPayment.objects.count() == 1

    def test_scope_and_permissions(self, make_staff, manager, ops, shop, pay_later):
        """P8-TC-LG-08: another store's manager gets "not found" (IDOR); Store Staff has no
        permission; Ops may record but not reverse or refund; an unknown id is "not found"."""
        other = make_staff(roles.STORE_MANAGER, shop.other_store_model)
        with pytest.raises(ValidationError) as exc:
            pay(other, pay_later, "10")
        assert staff_payments.MSG_NOT_FOUND in str(exc.value)
        with pytest.raises(ValidationError):
            staff_payments.record_staff_payment(manager, 999999, amount="1", method="CASH")
        staff = make_staff(roles.STORE_STAFF, shop.store_model)
        with pytest.raises(PermissionDenied):
            pay(staff, pay_later, "10")
        record = pay(ops, pay_later, "10")
        with pytest.raises(PermissionDenied):
            staff_payments.reverse_staff_payment(ops, record.payment.pk, reason="typo")
        with pytest.raises(PermissionDenied):
            staff_payments.refund_staff_payment(
                ops, pay_later.pk, amount="1", method="CASH", reason="x"
            )
        with pytest.raises(ValidationError) as exc:
            staff_payments.reverse_staff_payment(other, record.payment.pk, reason="typo")
        assert staff_payments.MSG_PAYMENT_NOT_FOUND in str(exc.value)
        assert fresh(pay_later).amount_received == D("10.00")

    def test_store_manager_has_reverse_permission(self, manager, ops):
        assert staff_payments.can_reverse_payment(manager)
        assert not staff_payments.can_reverse_payment(ops)
        assert roles.ORDER_REVERSE_PAYMENT in roles.ROLE_PERMISSIONS[roles.STORE_MANAGER]

    def test_rows_are_append_only(self, manager, pay_later):
        """P8-TC-LG-09: a recorded payment cannot be changed or deleted."""
        payment = pay(manager, pay_later, "10").payment
        payment.amount = D("20")
        with pytest.raises(AppendOnlyError):
            payment.save()
        with pytest.raises(AppendOnlyError):
            payment.delete()


class TestReversalAndRefund:
    def test_reversal(self, manager, pay_later):
        """P8-TC-LG-10: reversing a payment that completed the bill: PAYMENT_PENDING again,
        paid_later_at and store mode cleared, a REVERSAL row; a repeat returns it; a reversal
        cannot be reversed; the reason is required."""
        payment = pay(manager, pay_later, "558", "UPI").payment
        assert fresh(pay_later).payment_status == "COD_COLLECTED"
        with pytest.raises(ValidationError) as exc:
            staff_payments.reverse_staff_payment(manager, payment.pk, reason="  ")
        assert "reason" in exc.value.error_dict
        result = staff_payments.reverse_staff_payment(manager, payment.pk, reason="Wrong order")
        assert result.created
        assert (result.payment.kind, result.payment.reversal_of_id) == ("REVERSAL", payment.pk)
        order = fresh(pay_later)
        assert (order.payment_status, order.amount_received) == ("PAYMENT_PENDING", D("0.00"))
        assert (order.paid_later_at, order.store_payment_mode) == (None, "")
        again = staff_payments.reverse_staff_payment(manager, payment.pk, reason="again")
        assert (again.created, again.payment.pk) == (False, result.payment.pk)
        with pytest.raises(ValidationError):
            staff_payments.reverse_staff_payment(manager, result.payment.pk, reason="x")
        assert AuditLog.objects.filter(action="order.payment_reverse").count() == 1

    def test_partial_reversal_status(self, manager, pay_later):
        pay(manager, pay_later, "300")
        second = pay(manager, pay_later, "258").payment
        staff_payments.reverse_staff_payment(manager, second.pk, reason="bounced cheque")
        order = fresh(pay_later)
        assert (order.payment_status, order.amount_received) == ("PARTIALLY_PAID", D("300.00"))

    def test_cancel_with_payments_needs_settlement(self, manager, pay_later):
        """P8-TC-LG-11: a partly paid order cancelled: FAILED, the payment kept (received ₹100,
        nothing due), flagged needs_settlement; no new payment; a refund above the extra is
        refused; a ₹100 refund settles it. Nothing is refunded automatically."""
        pay(manager, pay_later, "100")
        store_ops.cancel_by_staff(pay_later.pk, by=manager, reason="CUSTOMER_REQUEST")
        order = fresh(pay_later)
        assert (order.status, order.payment_status) == ("CANCELLED", "FAILED")
        assert order.amount_received == D("100.00")
        assert staff_payments.amount_due(order) == D("0.00")
        assert staff_payments.needs_settlement(order)
        annotated = staff_payments.with_dues(Order.objects.filter(pk=order.pk)).get()
        assert (annotated.amount_due, annotated.needs_settlement) == (D("0.00"), True)
        with pytest.raises(ValidationError) as exc:
            pay(manager, order, "1")
        assert amount_code(exc) == staff_payments.NOTHING_DUE
        refund = staff_payments.refund_staff_payment
        with pytest.raises(ValidationError) as exc:
            refund(manager, order.pk, amount="100.01", method="CASH", reason="cancelled")
        assert amount_code(exc) == staff_payments.AMOUNT_ABOVE_DUE
        with pytest.raises(ValidationError) as exc:
            refund(manager, order.pk, amount="100", method="CASH", reason="")
        assert "reason" in exc.value.error_dict
        done = refund(manager, order.pk, amount="100", method="CASH", reason="cancelled")
        assert done.payment.kind == "REFUND"
        order = fresh(order)
        assert (order.amount_received, order.payment_status) == (D("0.00"), "FAILED")
        assert not staff_payments.needs_settlement(order)
        with pytest.raises(ValidationError) as exc:
            refund(manager, order.pk, amount="1", method="CASH", reason="again")
        assert amount_code(exc) == staff_payments.NOTHING_DUE

    def test_reversal_after_refund_refused(self, manager, pay_later):
        payment = pay(manager, pay_later, "100").payment
        store_ops.cancel_by_staff(pay_later.pk, by=manager, reason="CUSTOMER_REQUEST")
        staff_payments.refund_staff_payment(
            manager, pay_later.pk, amount="100", method="UPI", reason="cancelled"
        )
        with pytest.raises(ValidationError):
            staff_payments.reverse_staff_payment(manager, payment.pk, reason="typo")


class TestMarkPaidAndHandover:
    def test_mark_paid_before_delivery_pays_the_rest(self, manager, pay_later):
        """P8-TC-LG-12: DL-88: mark paid works before delivery; after a partial payment it
        records one payment of the rest; a repeat changes nothing."""
        pay(manager, pay_later, "58")
        order = services.mark_staff_order_paid(manager, pay_later.pk, mode="UPI")
        assert (order.status, order.payment_status) == ("PLACED", "COD_COLLECTED")
        assert order.store_payment_mode == "UPI"
        amounts = list(OrderPayment.objects.order_by("id").values_list("amount", flat=True))
        assert amounts == [D("58.00"), D("500.00")]
        services.mark_staff_order_paid(manager, pay_later.pk, mode="CASH")
        assert OrderPayment.objects.count() == 2
        log = AuditLog.objects.get(action="order.mark_paid")
        assert log.changes["payment_status_change"] == ["PARTIALLY_PAID", "COD_COLLECTED"]

    def test_mark_paid_on_cancelled_does_nothing(self, manager, pay_later):
        store_ops.cancel_by_staff(pay_later.pk, by=manager, reason="CUSTOMER_REQUEST")
        order = services.mark_staff_order_paid(manager, pay_later.pk, mode="CASH")
        assert order.payment_status == "FAILED"
        assert not OrderPayment.objects.exists()

    def test_mark_paid_zero_bill(self, manager, shop):
        from apps.stores.models import PricingConfig

        PricingConfig.objects.create(store=shop.store_model, min_order_value=D("0"))
        lines = [{"variant_id": shop.canola_1l.pk, "quantity": 1, "unit_price": "0"}]
        order = place_self(manager, shop, lines=lines, mode="PAY_LATER").order
        paid = services.mark_staff_order_paid(manager, order.pk, mode="CASH")
        assert paid.payment_status == "COD_COLLECTED"
        assert not OrderPayment.objects.exists()

    def test_handover_payment_pays_the_rest(self, manager, pay_later):
        """P8-TC-LG-13: T15 with a payment mode on a partly paid pay-later order records the
        rest as one payment; without a mode it stays partly paid."""
        pay(manager, pay_later, "158")
        to_packed(pay_later, manager)
        services.complete_self_order(manager, pay_later.pk, payment_mode="CASH")
        order = fresh(pay_later)
        assert (order.status, order.payment_status) == ("DELIVERED", "COD_COLLECTED")
        assert order.amount_received == TOTAL
        assert OrderPayment.objects.filter(order=order).count() == 2

    def test_handover_without_mode_keeps_partial(self, manager, pay_later):
        pay(manager, pay_later, "158")
        to_packed(pay_later, manager)
        services.complete_self_order(manager, pay_later.pk)
        order = fresh(pay_later)
        assert (order.status, order.payment_status) == ("DELIVERED", "PARTIALLY_PAID")

    def test_lower_bill_after_payment(self, manager, shop):
        """P8-TC-LG-14: T8a lowers the bill of a partly paid order to what was received: it
        becomes COD_COLLECTED."""
        lines = [
            {"variant_id": shop.canola_1l.pk, "quantity": 2},
            {"variant_id": shop.chia.pk, "quantity": 1},
        ]
        order = place_self(manager, shop, lines=lines, mode="PAY_LATER").order
        assert order.grand_total == D("677.00")
        pay(manager, order, "558")
        store_ops.accept_order(order.pk, by=manager)
        chia = order.items.get(variant=shop.chia)
        store_ops.mark_item_unavailable(order.pk, chia.pk, unavailable=1, by=manager)
        order = fresh(order)
        assert (order.grand_total, order.payment_status) == (TOTAL, "COD_COLLECTED")
        assert not staff_payments.needs_settlement(order)


# --------------------------------------------------------------------------- saved customers


class TestCustomerBook:
    def test_auto_save_and_no_duplicates(self, manager, shop):
        """P8-TC-LG-15: a staff order saves its customer in the store's book once; a second
        order for the same phone reuses it (the name is not overwritten); opt-out saves
        nothing."""
        place_self(manager, shop, name="Ravi Kumar")
        place_self(manager, shop, name="Ravi K")
        entry = StaffCustomer.objects.get()
        assert (entry.store, entry.name, entry.phone) == (shop.store_model, "Ravi Kumar", PHONE)
        assert entry.created_by == manager
        place_self(manager, shop, phone="+919800000021", save_customer=False)
        assert StaffCustomer.objects.count() == 1

    def test_create_update_and_scope(self, make_staff, manager, shop):
        """P8-TC-LG-16: create (phone normalised, GSTIN upper-cased), duplicate refused with the
        existing id, invalid GSTIN/email refused, update, deactivate; another store's manager
        gets "not found" (IDOR) and cannot save into a store that is not theirs."""
        entry = customer_book.create_saved_customer(
            manager,
            shop.store_model,
            phone="98123 45678",
            name="Ravi Kumar",
            business_name="Ravi Traders",
            gstin="06aaacj1234f1z5",
            email="Ravi@Example.com",
        )
        assert (entry.phone, entry.gstin, entry.email) == (
            PHONE,
            "06AAACJ1234F1Z5",
            "ravi@example.com",
        )
        with pytest.raises(ValidationError) as exc:
            customer_book.create_saved_customer(
                manager, shop.store_model, phone=PHONE, name="Other"
            )
        error = exc.value.error_dict["phone"][0]
        assert (error.code, error.params["id"]) == (customer_book.DUPLICATE, entry.pk)
        for field, value in (("gstin", "123"), ("email", "nope")):
            with pytest.raises(ValidationError) as exc:
                customer_book.create_saved_customer(
                    manager,
                    shop.store_model,
                    phone="+919800000031",
                    name="X",
                    **{field: value},
                )
            assert field in exc.value.error_dict
        with pytest.raises(ValidationError) as exc:
            customer_book.create_saved_customer(manager, shop.store_model, phone="1", name="X")
        assert "phone" in exc.value.error_dict
        updated = customer_book.update_saved_customer(
            manager, entry.pk, notes="Pays monthly", is_active=False
        )
        assert (updated.notes, updated.is_active) == ("Pays monthly", False)
        assert not customer_book.saved_customers(manager).exists()
        assert customer_book.saved_customers(manager, include_inactive=True).count() == 1
        with pytest.raises(TypeError):
            customer_book.update_saved_customer(manager, entry.pk, phone="+919800000032")
        other = make_staff(roles.STORE_MANAGER, shop.other_store_model)
        with pytest.raises(ValidationError):
            customer_book.get_saved_customer(other, entry.pk)
        with pytest.raises(ValidationError):
            customer_book.update_saved_customer(other, entry.pk, name="Hacked")
        with pytest.raises(ValidationError):
            customer_book.create_saved_customer(other, shop.store_model, phone=PHONE, name="X")
        assert not customer_book.saved_customers(other, include_inactive=True).exists()
        staff = make_staff(roles.STORE_STAFF, shop.store_model)
        with pytest.raises(PermissionDenied):
            customer_book.saved_customers(staff)

    def test_search(self, manager, shop):
        customer_book.create_saved_customer(
            manager, shop.store_model, phone=PHONE, name="Ravi Kumar", business_name="Ravi Oils"
        )
        customer_book.create_saved_customer(
            manager, shop.store_model, phone="+919800000041", name="Sita"
        )
        names = lambda q: [c.name for c in customer_book.saved_customers(manager, q=q)]  # noqa: E731
        assert names("ravi") == ["Ravi Kumar"]
        assert names("oils") == ["Ravi Kumar"]
        assert names("0000041") == ["Sita"]
        assert names("") == ["Ravi Kumar", "Sita"]

    def test_order_from_saved_customer(self, manager, shop, address, user):
        """P8-TC-LG-17: `saved_customer_id` replaces phone and name; a RIDER order without an
        address uses the saved default address; another store's or a switched-off entry is
        refused."""
        entry = customer_book.create_saved_customer(
            manager,
            shop.store_model,
            phone=user.phone,
            name="Asha Traders",
            default_address_id=address.pk,
        )
        order = services.place_staff_order(
            manager,
            shop.store_model,
            saved_customer_id=entry.pk,
            lines=[{"variant_id": shop.canola_1l.pk, "quantity": 2}],
            fulfilment="RIDER",
            payment_mode="PAY_LATER",
        ).order
        assert order.user == user
        assert order.address_snapshot["house"] == address.house
        self_order = place_self(manager, shop, phone="", name="", saved_customer_id=entry.pk)
        assert self_order.order.address_snapshot["receiver_name"] == "Asha Traders"
        assert StaffCustomer.objects.count() == 1
        customer_book.update_saved_customer(manager, entry.pk, is_active=False)
        with pytest.raises(ValidationError) as exc:
            place_self(manager, shop, phone="", name="", saved_customer_id=entry.pk)
        assert "saved_customer" in exc.value.error_dict
        with pytest.raises(ValidationError):
            services.place_staff_order(
                manager,
                shop.other_store_model,
                saved_customer_id=entry.pk,
                lines=[{"variant_id": shop.canola_1l.pk, "quantity": 1}],
                fulfilment="SELF",
                payment_mode="CASH",
            )

    def test_rider_order_saves_default_address(self, manager, shop, address, user):
        place_rider(manager, shop, address_id=address.pk, phone=user.phone)
        entry = StaffCustomer.objects.get(user=user)
        assert entry.default_address == address


# --------------------------------------------------------------------------- ledger


class TestLedger:
    def test_running_balance_and_totals(self, manager, shop):
        """P8-TC-LG-18: pay-later order A ₹558 (paid ₹200), a normal order (history only, no
        effect), pay-later order B ₹558 paid ₹100 then cancelled: the running balance, the
        totals (billed 558, received 300, outstanding 258) and B flagged for settlement."""
        a = place_self(manager, shop, mode="PAY_LATER").order
        pay(manager, a, "200", "UPI")
        normal = place_self(manager, shop).order
        b = place_self(manager, shop, mode="PAY_LATER").order
        pay(manager, b, "100")
        store_ops.cancel_by_staff(b.pk, by=manager, reason="CUSTOMER_REQUEST")
        entry = StaffCustomer.objects.get()
        book = ledger.customer_ledger(manager, entry.pk)
        rows = [(e.kind, e.order_id, e.debit, e.credit, e.balance) for e in book.entries]
        assert rows == [
            ("ORDER", a.pk, TOTAL, D("0"), TOTAL),
            ("PAYMENT", a.pk, D("0"), D("200.00"), D("358.00")),
            ("ORDER", normal.pk, D("0"), D("0"), D("358.00")),
            ("ORDER", b.pk, TOTAL, D("0"), D("916.00")),
            ("PAYMENT", b.pk, D("0"), D("100.00"), D("816.00")),
            ("ORDER_CANCELLED", b.pk, D("0"), TOTAL, D("258.00")),
        ]
        assert not book.entries[2].pay_later
        assert (book.total_billed, book.total_received, book.outstanding) == (
            TOTAL,
            D("300.00"),
            D("258.00"),
        )
        assert book.closing_balance == book.outstanding
        assert book.needs_settlement_order_ids == [b.pk]
        staff_payments.refund_staff_payment(
            manager, b.pk, amount="100", method="CASH", reason="cancelled"
        )
        book = ledger.customer_ledger(manager, entry.pk)
        assert (book.entries[-1].kind, book.entries[-1].balance) == ("REFUND", D("358.00"))
        assert book.outstanding == D("358.00")
        assert book.needs_settlement_order_ids == []

    def test_date_range(self, manager, shop):
        """P8-TC-LG-19: entries before `date_from` make the opening balance; a range after
        everything is empty with opening = closing = outstanding."""
        order = place_self(manager, shop, mode="PAY_LATER").order
        pay(manager, order, "58")
        entry = StaffCustomer.objects.get()
        tomorrow = timezone.localdate(timezone.now(), staff_payments._ist()) + timedelta(days=1)
        book = ledger.customer_ledger(manager, entry.pk, date_from=tomorrow)
        assert book.entries == []
        assert book.opening_balance == book.closing_balance == D("500.00")
        yesterday = tomorrow - timedelta(days=2)
        book = ledger.customer_ledger(manager, entry.pk, date_to=yesterday)
        assert (book.entries, book.closing_balance) == ([], D("0.00"))
        assert book.outstanding == D("500.00")

    def test_ledger_scope(self, make_staff, manager, shop):
        place_self(manager, shop, mode="PAY_LATER")
        entry = StaffCustomer.objects.get()
        other = make_staff(roles.STORE_MANAGER, shop.other_store_model)
        with pytest.raises(ValidationError):
            ledger.customer_ledger(other, entry.pk)

    def test_balances(self, make_staff, manager, shop, django_assert_max_num_queries):
        """P8-TC-LG-20: `customer_balances`: billed, received, outstanding and settlement counts
        per saved customer from subqueries (a fixed number of queries), highest outstanding
        first, scoped to the user's stores."""
        a = place_self(manager, shop, mode="PAY_LATER").order
        pay(manager, a, "100")
        b = place_self(manager, shop, mode="PAY_LATER", phone="+919800000051", name="Sita").order
        pay(manager, b, "50")
        store_ops.cancel_by_staff(b.pk, by=manager, reason="CUSTOMER_REQUEST")
        place_self(manager, shop, phone="+919800000052", name="Mohan")
        with django_assert_max_num_queries(3):
            rows = list(ledger.customer_balances(manager))
        got = {
            r.name: (r.total_billed, r.total_received, r.outstanding, r.settlement_orders)
            for r in rows
        }
        assert got == {
            "Ravi Kumar": (TOTAL, D("100.00"), D("458.00"), 0),
            "Sita": (D("0.00"), D("50.00"), D("-50.00"), 1),
            "Mohan": (D("0.00"), D("0.00"), D("0.00"), 0),
        }
        assert rows[0].name == "Ravi Kumar"
        assert {r.name for r in ledger.customer_balances(manager, only_outstanding=True)} == {
            "Ravi Kumar",
            "Sita",
        }
        other = make_staff(roles.STORE_MANAGER, shop.other_store_model)
        assert not ledger.customer_balances(other).exists()


# --------------------------------------------------------------------------- reports, invoice


def test_sales_summary_counts_only_the_unpaid_part(manager, shop, pay_later):
    """P8-TC-LG-21: the sales summary's payment_pending is what is still owed after a partial
    payment."""
    from apps.reports import registry
    from apps.stores.models import DarkStore

    pay(manager, pay_later, "200")
    day = timezone.localdate(timezone.now(), registry.ist())
    query = registry.ReportQuery(
        stores=DarkStore.objects.filter(pk=shop.store_model.pk), start=day, end=day
    )
    spec = registry.REPORTS["sales_summary"]
    row = dict(zip(spec.columns, next(iter(spec.build(query))), strict=True))
    assert (row["payment_pending"], row["gmv"]) == (D("358.00"), TOTAL)


def test_invoice_payment_lines(manager, shop, pay_later):
    """P8-TC-LG-22: the invoice shows the amount received and the remaining due; paid in full
    it shows "Amount paid"; normal orders keep their line."""
    assert invoices.payment_lines(fresh(pay_later)) == [("Amount due (pay later)", "558.00")]
    pay(manager, pay_later, "200")
    assert invoices.payment_lines(fresh(pay_later)) == [
        ("Amount received", "200.00"),
        ("Amount due (pay later)", "358.00"),
    ]
    pay(manager, pay_later, "358")
    assert invoices.payment_lines(fresh(pay_later)) == [("Amount paid", "558.00")]
    normal = place_self(manager, shop, phone="+919800000061").order
    assert invoices.payment_lines(normal) == [("Amount due (cash on delivery)", "558.00")]


def test_invoice_pdf_forgotten_after_payment(
    manager, shop, pay_later, django_capture_on_commit_callbacks
):
    """The stored PDF is dropped after a payment so the next download shows the new due."""
    from django.core.files.base import ContentFile

    to_packed(pay_later, manager)
    services.complete_self_order(manager, pay_later.pk)
    invoice = invoices.ensure_invoice(pay_later.pk)
    invoice.pdf.save("invoice.pdf", ContentFile(b"%PDF"), save=True)
    with django_capture_on_commit_callbacks(execute=True):
        pay(manager, pay_later, "100")
    invoice.refresh_from_db()
    assert not invoice.pdf


def test_apps_never_see_partially_paid():
    """P8-TC-LG-23: PARTIALLY_PAID is staff-only: the apps' enum lacks it and it maps to
    COD_PENDING; the exported schema is unchanged."""
    from pathlib import Path

    import yaml
    from django.conf import settings

    assert "PARTIALLY_PAID" in PaymentStatus.values
    assert "PARTIALLY_PAID" not in AppPaymentStatus.values
    assert app_payment_status("PARTIALLY_PAID") == "COD_PENDING"
    schema = yaml.safe_load(
        (Path(settings.BASE_DIR) / "openapi" / "schema.yaml").read_text(encoding="utf-8")
    )
    assert "PARTIALLY_PAID" not in schema["components"]["schemas"]["PaymentStatusEnum"]["enum"]


# --------------------------------------------------------------------------- backfill migration


def test_backfill_migration_is_idempotent(manager, shop):
    """P8-TC-LG-24: a pay-later order marked paid before the ledger (COD_COLLECTED, no
    payments) gets one synthetic payment and `amount_received`; running it again changes
    nothing; customers of staff orders get a saved entry once."""
    migration = importlib.import_module("apps.orders.migrations.0014_backfill_customer_ledger")
    order = place_self(manager, shop, mode="PAY_LATER", save_customer=False).order
    paid_at = timezone.now() - timedelta(hours=2)
    Order.objects.filter(pk=order.pk).update(
        payment_status="COD_COLLECTED", store_payment_mode="UPI", paid_later_at=paid_at
    )
    unpaid = place_self(
        manager, shop, mode="PAY_LATER", phone="+919800000071", save_customer=False
    ).order
    for _ in range(2):
        migration.backfill_payments(django_apps, None)
        migration.backfill_customers(django_apps, None)
    payment = OrderPayment.objects.get()
    assert (payment.order_id, payment.amount, payment.method) == (order.pk, TOTAL, "UPI")
    assert (payment.paid_at, payment.client_token) == (paid_at, "backfill")
    assert fresh(order).amount_received == TOTAL
    assert fresh(unpaid).amount_received == D("0.00")
    entries = StaffCustomer.objects.select_related("user")
    assert sorted((e.store_id, e.user.phone, e.created_by_id) for e in entries) == [
        (shop.store_model.pk, "+919800000071", manager.pk),
        (shop.store_model.pk, PHONE, manager.pk),
    ]
    assert User.objects.filter(phone=PHONE).exists()
    book = ledger.customer_ledger(manager, StaffCustomer.objects.get(user__phone=PHONE).pk)
    assert book.outstanding == D("0.00")
