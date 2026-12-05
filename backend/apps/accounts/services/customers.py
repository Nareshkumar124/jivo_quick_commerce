"""Customer moderation for the panel (05 §2 Customers): block and unblock.

The admin's Customers actions call these (one call per selected customer). Each one:
- runs in one transaction and locks the user row (`select_for_update`);
- refuses staff accounts and anonymised accounts with a `ValidationError` (message for the
  admin's flash), and an unknown id the same way;
- returns True when it changed something, False when the customer was already in that state;
- records the actor as an admin `LogEntry` on the Customer (shown in the admin's History).

Why `LogEntry` and not model history: the full `AuditLog` (05 §5, 07 §2.10) arrives with
Phases 4-8. Until then the built-in admin log records who did what and when without a new table
or migration. Its `object_repr` never holds personal data ("Customer 42", not the phone), and
`auth.anonymise_user()` scrubs it anyway. django-simple-history on `User` would copy the phone,
name and email into every history row, which anonymisation would then have to rewrite.

Permission checks belong to the caller (the admin action requires `accounts.change_customer`;
"Anonymise now" requires `accounts.anonymise_customer`, DL-35: Super Admin only).
"""

import re

from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import Customer, Device, User
from apps.accounts.services.auth import revoke_all_tokens

MSG_NOT_FOUND = "This customer does not exist."
MSG_STAFF = "Staff accounts are managed under Staff users, not blocked as customers."
MSG_ANONYMISED = "This account has been anonymised; it cannot be blocked or unblocked."
LOG_BLOCKED = "Blocked: deactivated, signed out everywhere, push devices deactivated."
LOG_UNBLOCKED = "Unblocked: can sign in again."


def customer_log_repr(user_id: int) -> str:
    """The `LogEntry.object_repr` used for customers: no personal data."""
    return f"Customer {user_id}"


def _locked_customer(user_id: int) -> User:
    user = User.objects.select_for_update().filter(pk=user_id).first()
    if user is None:
        raise ValidationError(MSG_NOT_FOUND, code="not_found")
    if user.is_staff or user.is_superuser:
        raise ValidationError(MSG_STAFF, code="staff")
    if user.anonymised_at is not None:
        raise ValidationError(MSG_ANONYMISED, code="anonymised")
    return user


def _require_actor(by: User | None) -> None:
    if by is None or by.pk is None:
        raise ValueError("block/unblock need the acting staff user (`by`).")


def _record(by: User, user: User, message: str) -> None:
    LogEntry.objects.create(
        user_id=by.pk,
        content_type=ContentType.objects.get_for_model(Customer, for_concrete_model=False),
        object_id=str(user.pk),
        object_repr=customer_log_repr(user.pk),
        action_flag=CHANGE,
        change_message=message,
    )


def block_customer(user_id: int, *, by: User) -> bool:
    """Deactivate the customer, revoke every refresh token and deactivate their push devices.
    Access tokens stop working at once (inactive users fail authentication). False if the
    customer was already blocked."""
    _require_actor(by)
    with transaction.atomic():
        user = _locked_customer(user_id)
        if not user.is_active:
            return False
        user.is_active = False
        user.save(update_fields=["is_active", "updated_at"])
        Device.objects.filter(user=user, is_active=True).update(
            is_active=False, updated_at=timezone.now()
        )
        revoke_all_tokens(user)
        _record(by, user, LOG_BLOCKED)
    return True


def unblock_customer(user_id: int, *, by: User) -> bool:
    """Reactivate a blocked customer. They sign in again with an OTP (tokens stay revoked;
    devices re-register after login). False if the customer was not blocked."""
    _require_actor(by)
    with transaction.atomic():
        user = _locked_customer(user_id)
        if user.is_active:
            return False
        user.is_active = True
        user.save(update_fields=["is_active", "updated_at"])
        _record(by, user, LOG_UNBLOCKED)
    return True


# --------------------------------------------------------------------------- COD block (T-405c)

LOG_COD_BLOCKED = "Cash on delivery blocked: COD is not offered at checkout."
LOG_COD_ALLOWED = "Cash on delivery allowed again."
MSG_COD_ANONYMISED = "This account has been anonymised; its COD setting cannot change."
MSG_COD_LIFT_NO_PERMISSION = (
    "Only Super Admin and Ops can allow cash on delivery again for a blocked customer."
)

AUDIT_COD_BLOCKED = "accounts.cod_blocked"
AUDIT_COD_ALLOWED = "accounts.cod_block_lifted"  # the action `delivery.services.ops` uses too


def can_lift_cod_block(user) -> bool:
    """DL-61 (d), 05 §3: `delivery.lift_cod_block` (Super Admin, Ops), the same check as
    `delivery.services.ops.lift_cod_block`."""
    from apps.accounts.roles import COD_BLOCK_LIFT

    return bool(user and user.is_active and user.is_staff and user.has_perm(COD_BLOCK_LIFT))


def set_cod_blocked(user_id: int, blocked: bool, *, by: User) -> bool:
    """Set `User.cod_blocked` (08 T2: COD is not offered to the customer; 08 §6.4 repeated
    refusals). Moved here from the admin's interim copy (T-405c), same signature and behaviour:
    one transaction with the row locked; staff, anonymised and unknown accounts refused with a
    `ValidationError`; True only when the flag changed. Recorded twice, with no personal data:
    an admin `LogEntry` on the Customer ("Customer 42"; the admin's "Last COD change" reads it)
    and a `core.AuditLog` entry (05 §5, like every other staff mutation).

    Allowing COD again is "ops lift the block" of DL-61 (d): it needs `delivery.lift_cod_block`
    (Super Admin, Ops; `PermissionDenied` otherwise, before anything is read or written, code
    review of T-405c) and sets `cod_block_lifted_at`, so only refused COD deliveries after it
    count towards the next automatic block (the count restarts), exactly as
    `delivery.services.ops.lift_cod_block` does. Blocking keeps its rule: the caller checks the
    Customer `change` permission. No other side effects: orders already placed are not
    touched; the next cart read shows or hides COD."""
    from apps.core import audit

    if by is None or by.pk is None:
        raise ValueError("set_cod_blocked needs the acting staff user (`by`).")
    if not blocked and not can_lift_cod_block(by):
        raise PermissionDenied(MSG_COD_LIFT_NO_PERMISSION)
    with transaction.atomic():
        user = User.objects.select_for_update().filter(pk=user_id).first()
        if user is None:
            raise ValidationError(MSG_NOT_FOUND, code="not_found")
        if user.is_staff or user.is_superuser:
            raise ValidationError(MSG_STAFF, code="staff")
        if user.anonymised_at is not None:
            raise ValidationError(MSG_COD_ANONYMISED, code="anonymised")
        if user.cod_blocked == blocked:
            return False
        now = timezone.now()
        changes = {"cod_blocked": blocked, "updated_at": now}
        if not blocked:
            changes["cod_block_lifted_at"] = now
        User.objects.filter(pk=user.pk).update(**changes)
        _record(by, user, LOG_COD_BLOCKED if blocked else LOG_COD_ALLOWED)
        audit.record(by, AUDIT_COD_BLOCKED if blocked else AUDIT_COD_ALLOWED, user, {})
    return True


# --------------------------------------------------------------------------- walk-in customers

MSG_PHONE_INVALID = "Enter a 10-digit Indian mobile number."
MSG_NAME_REQUIRED = "Enter the customer's name."
MSG_STAFF_PHONE = "This number belongs to a staff account. Use the customer's own number."
MSG_INACTIVE = "This customer's account is blocked or being deleted."
_TEN_DIGITS = re.compile(r"^[6-9][0-9]{9}\Z")
NAME_MAX_LENGTH = User._meta.get_field("name").max_length


def normalise_mobile(phone: str | None) -> str:
    """An Indian mobile typed by staff (`98765 43210`, `+91 98765-43210`, `09876543210`) as
    E.164 (`+919876543210`), or `ValidationError`."""
    digits = re.sub(r"[\s\-()]", "", phone or "")
    if digits.startswith("+91"):
        digits = digits[3:]
    elif len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not _TEN_DIGITS.match(digits):
        raise ValidationError({"customer_phone": [MSG_PHONE_INVALID]})
    return f"+91{digits}"


def clean_customer_name(name: str | None) -> str:
    name = " ".join((name or "").split())
    if not name:
        raise ValidationError({"customer_name": [MSG_NAME_REQUIRED]})
    return name[:NAME_MAX_LENGTH]


def find_or_create_walk_in(phone: str, name: str) -> tuple[User, bool]:
    """08 §2.2 (manual orders): the customer with this login phone, or a new one created with it
    and `name` (no OTP, no password; they can sign in to the app later with the same number).
    An existing customer's name is never changed. Refuses (`ValidationError` on
    `customer_phone`) a staff account and a blocked, deleted or anonymised one. `phone` is
    E.164 (`normalise_mobile`). Safe against a concurrent create (savepoint + re-read)."""
    user = User.objects.filter(phone=phone).first()
    created = False
    if user is None:
        try:
            with transaction.atomic():
                user = User.objects.create_user(phone=phone, name=name)
                created = True
        except IntegrityError:  # created concurrently by another request
            user = User.objects.get(phone=phone)
    if user.is_staff or user.is_superuser:
        raise ValidationError({"customer_phone": [MSG_STAFF_PHONE]})
    if not user.is_active or user.deleted_at is not None or user.anonymised_at is not None:
        raise ValidationError({"customer_phone": [MSG_INACTIVE]})
    return user, created
