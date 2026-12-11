"""Saved customers: a store's customer book for staff orders (08 §2.2, owner decisions
2026-12-11, DL-88).

A `StaffCustomer` is one store's entry for a customer `User` (the identity, found or created by
phone exactly like a staff order, `accounts.services.customers.find_or_create_walk_in`). One
entry per (store, customer), so a phone is never saved twice in one store; the same customer
may be saved in two stores with different details.

Permission: writes need `orders.create_staff_order` (Super Admin, Ops, Store Manager), like
every staff order action; reads (`saved_customers`, `get_saved_customer`, the ledger) also allow
the view-only Finance role (`orders.ledger.can_view_ledger`, owner decision 2026-12-11). Rows
are scoped to the user's stores (`stores_for`), and another store's entry is "not found". The
panel reads and writes only through these functions.
"""

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as FormError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Q

from apps.core import audit
from apps.orders.models import StaffCustomer

MSG_NOT_FOUND = "Saved customer not found."
MSG_NO_PERMISSION = "You do not have permission to do this."
MSG_DUPLICATE = "This customer is already saved in this store."
MSG_GSTIN = "Enter a 15-character GSTIN, e.g. 06AAACJ1234F1Z5."
MSG_EMAIL = "Enter a valid email address."
MSG_ADDRESS = "Choose one of this customer's saved addresses."
MSG_INACTIVE = "This saved customer is switched off. Switch them on first."
DUPLICATE = "DUPLICATE"  # `ValidationError.code` on `phone`; `params["id"]` = the saved entry

_TEXT_FIELDS = {"business_name": 120, "notes": 1000}
EDITABLE = ("name", "business_name", "gstin", "email", "notes", "default_address_id", "is_active")


def _require(by) -> None:
    from apps.orders.services import can_create_staff_orders

    if not can_create_staff_orders(by):
        raise PermissionDenied(MSG_NO_PERMISSION)


def _require_view(by) -> None:
    from apps.orders.ledger import can_view_ledger

    if not can_view_ledger(by):
        raise PermissionDenied(MSG_NO_PERMISSION)


def _valid_id(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def saved_customers(by, *, store=None, q: str = "", include_inactive: bool = False):
    """The saved customers of the user's stores (optionally one `store`, a `DarkStore` or id),
    active only unless `include_inactive`, searched by `q` (name, business name or phone,
    contains), by name. Store, user and default address are joined."""
    from apps.stores.services import stores_for

    _require_view(by)
    queryset = StaffCustomer.objects.filter(store__in=stores_for(by)).select_related(
        "store", "user", "default_address"
    )
    if store is not None:
        store_id = getattr(store, "pk", store)
        queryset = queryset.filter(store_id=store_id) if _valid_id(store_id) else queryset.none()
    if not include_inactive:
        queryset = queryset.filter(is_active=True)
    term = " ".join((q or "").split())
    if term:
        digits = "".join(ch for ch in term if ch.isdigit())
        match = Q(name__icontains=term) | Q(business_name__icontains=term)
        if len(digits) >= 3:
            match |= Q(user__phone__contains=digits[-10:])
        queryset = queryset.filter(match)
    return queryset.order_by("name", "id")


def get_saved_customer(by, customer_id: int) -> StaffCustomer:
    """One saved customer of the user's stores (active or not), else "not found"."""
    customer = None
    if _valid_id(customer_id):
        customer = saved_customers(by, include_inactive=True).filter(pk=customer_id).first()
    if customer is None:
        raise FormError(MSG_NOT_FOUND)
    return customer


def saved_for_order(by, store, customer_id) -> StaffCustomer:
    """`place_staff_order(saved_customer_id=...)`: an active saved customer of that store."""
    _require(by)
    customer = None
    if _valid_id(customer_id):
        customer = saved_customers(by, store=store).filter(pk=customer_id).first()
    if customer is None:
        raise FormError({"saved_customer": [MSG_NOT_FOUND]})
    return customer


def default_address_id(customer: StaffCustomer) -> int | None:
    """The saved default address, if it is still a live address of the customer."""
    from apps.accounts.services.addresses import live_addresses

    if customer.default_address_id is None:
        return None
    live = live_addresses(customer.user).filter(pk=customer.default_address_id).exists()
    return customer.default_address_id if live else None


# --------------------------------------------------------------------------- input


def _remap(exc: FormError, field: str) -> FormError:
    messages = [m for errors in exc.message_dict.values() for m in errors]
    return FormError({field: messages})


def _clean(data: dict, user) -> dict:
    """The editable fields present in `data`, cleaned (unknown keys ignored)."""
    from apps.accounts.services import customers
    from apps.accounts.services.addresses import live_addresses
    from apps.stores.models import gstin_validator

    cleaned = {}
    if "name" in data:
        try:
            cleaned["name"] = customers.clean_customer_name(data["name"])
        except FormError as exc:
            raise _remap(exc, "name") from None
    for field, limit in _TEXT_FIELDS.items():
        if field in data:
            text = str(data[field] or "").strip()
            cleaned[field] = text[:limit] if field == "notes" else " ".join(text.split())[:limit]
    if "gstin" in data:
        gstin = "".join(str(data["gstin"] or "").split()).upper()
        if gstin:
            try:
                gstin_validator(gstin)
            except FormError:
                raise FormError({"gstin": [MSG_GSTIN]}) from None
        cleaned["gstin"] = gstin
    if "email" in data:
        email = str(data["email"] or "").strip().lower()
        if email:
            try:
                validate_email(email)
            except FormError:
                raise FormError({"email": [MSG_EMAIL]}) from None
        cleaned["email"] = email[:254]
    if "default_address_id" in data:
        address_id = data["default_address_id"]
        if address_id in (None, ""):
            cleaned["default_address_id"] = None
        else:
            if not _valid_id(address_id) or not live_addresses(user).filter(pk=address_id).exists():
                raise FormError({"default_address": [MSG_ADDRESS]})
            cleaned["default_address_id"] = address_id
    if "is_active" in data:
        cleaned["is_active"] = bool(data["is_active"])
    return cleaned


def _audit(by, action: str, customer: StaffCustomer, fields, ip) -> None:
    # No personal data in the audit log (ids and field names only).
    audit.record(
        by,
        action,
        customer,
        {"store_id": customer.store_id, "user_id": customer.user_id, "fields": sorted(fields)},
        ip=ip,
    )


# --------------------------------------------------------------------------- writes


def create_saved_customer(
    by,
    store,
    *,
    phone: str,
    name: str,
    business_name: str = "",
    gstin: str = "",
    email: str = "",
    notes: str = "",
    default_address_id: int | None = None,
    ip: str | None = None,
) -> StaffCustomer:
    """Save a customer in one of the user's stores. The customer `User` is found by `phone` or
    created (no OTP; refused for staff, blocked or deleted accounts). Already saved in that
    store: `ValidationError` on `phone` (code DUPLICATE, `params["id"]`). Errors are keyed by
    the form fields (`phone`, `name`, `gstin`, `email`, `default_address`)."""
    from apps.accounts.services import customers
    from apps.orders.services import _scoped_store

    _require(by)
    area = _scoped_store(by, store)
    try:
        phone = customers.normalise_mobile(phone)
    except FormError as exc:
        raise _remap(exc, "phone") from None
    fields = _clean_create(name, business_name, gstin, email, notes)
    with transaction.atomic():
        try:
            user, _ = customers.find_or_create_walk_in(phone, fields["name"])
        except FormError as exc:
            raise _remap(exc, "phone") from None
        if default_address_id is not None:
            fields.update(_clean({"default_address_id": default_address_id}, user))
        existing = StaffCustomer.objects.filter(store_id=area.pk, user=user).first()
        if existing is not None:
            raise _duplicate(existing)
        try:
            with transaction.atomic():
                customer = StaffCustomer.objects.create(
                    store_id=area.pk, user=user, created_by=by, **fields
                )
        except IntegrityError:  # saved concurrently
            raise _duplicate(StaffCustomer.objects.get(store_id=area.pk, user=user)) from None
        _audit(by, "orders.staff_customer_create", customer, fields, ip)
    return customer


def _clean_create(name, business_name, gstin, email, notes) -> dict:
    data = {
        "name": name,
        "business_name": business_name,
        "gstin": gstin,
        "email": email,
        "notes": notes,
    }
    return _clean(data, None)


def _duplicate(existing: StaffCustomer) -> FormError:
    return FormError(
        {"phone": [FormError(MSG_DUPLICATE, code=DUPLICATE, params={"id": existing.pk})]}
    )


def update_saved_customer(by, customer_id: int, *, ip: str | None = None, **changes):
    """Change a saved customer's details: any of `name`, `business_name`, `gstin`, `email`,
    `notes`, `default_address_id` (a live address of the customer, or None) and `is_active`.
    The phone (the identity) never changes: save the new number as a new customer. Unknown
    fields: `TypeError`. Returns the entry (unchanged when nothing differs)."""
    unknown = set(changes) - set(EDITABLE)
    if unknown:
        raise TypeError(f"Not editable: {sorted(unknown)}")
    _require(by)
    with transaction.atomic():
        customer = get_saved_customer(by, customer_id)
        customer = StaffCustomer.objects.select_for_update().get(pk=customer.pk)
        cleaned = _clean(changes, customer.user)
        changed = [field for field, value in cleaned.items() if getattr(customer, field) != value]
        if not changed:
            return customer
        for field in changed:
            setattr(customer, field, cleaned[field])
        customer.save(update_fields=[*changed, "updated_at"])
        _audit(by, "orders.staff_customer_update", customer, changed, ip)
    return customer


def remember(by, store_id: int, user, *, name: str, address=None) -> StaffCustomer:
    """The auto-save of `place_staff_order` (inside its transaction): the store's entry for
    `user`, created with `name` (and `address` as the default) if missing. An existing entry is
    never overwritten, except that it gets `address` as its default when it has none. A
    switched-off entry stays off."""
    customer = StaffCustomer.objects.filter(store_id=store_id, user=user).first()
    if customer is None:
        try:
            with transaction.atomic():
                customer = StaffCustomer.objects.create(
                    store_id=store_id,
                    user=user,
                    name=name,
                    default_address=address,
                    created_by=by,
                )
        except IntegrityError:  # saved concurrently by another order
            customer = StaffCustomer.objects.get(store_id=store_id, user=user)
        else:
            _audit(by, "orders.staff_customer_create", customer, ["name", "auto"], None)
            return customer
    if address is not None and customer.default_address_id is None:
        customer.default_address = address
        customer.save(update_fields=["default_address", "updated_at"])
    return customer
