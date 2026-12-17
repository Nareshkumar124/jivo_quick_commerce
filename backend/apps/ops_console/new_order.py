"""The Ops Console "New order" screen (08 §2.2 T2s, 05 §1.6): its form and read-only selectors.

Nothing here writes or computes money. The bill comes from `orders.services.staff_order_bill`
and placement from `orders.services.place_staff_order`, both through `order_actions`.

- Stores: the user's active stores (`stores_for`); the services re-check the scope.
- Lines travel in the form as `qty_<variant id>` fields (the bill partial renders them), so the
  whole form is the state: the HTMX bill preview and the final submit read the same fields.
- Customer lookup: by the typed phone. Roles with limited PII (05 §3, Store Manager) see the
  existing customer's name with a masked phone and their saved addresses as the locality only
  (no house, street or landmark); they can still pick one.
- Riders: online riders of the chosen store with no delivery and no pending offer, for staff
  who may dispatch (05 §3 "Manual dispatch"). The service assigns through manual assign.
- The form carries a one-time token (`token`), passed to the service as the idempotency key:
  a double submit returns the first order instead of a second one.
"""

import re
import secrets
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import F, Q
from unfold.widgets import (
    UnfoldAdminSelectWidget,
    UnfoldAdminTextareaWidget,
    UnfoldAdminTextInputWidget,
)

from apps.ops_console import capabilities
from apps.ops_console.pii import address_lines, can_view_full_phone, customer_label
from apps.ops_console.scoping import visible_stores

SELF = "SELF"
RIDER = "RIDER"
CASH = "CASH"
UPI = "UPI"
PAY_LATER = "PAY_LATER"
NEW_ADDRESS = "new"

LINE_PREFIX = "qty_"
# 08 §2.2 custom unit price: `price_<variant id>` is the typed price, `price_default_<id>` the
# normal price the input was prefilled with. Unchanged (equal) means no custom price, so a
# volume tier that moves the normal price never turns a prefilled value into an override.
PRICE_PREFIX = "price_"
PRICE_DEFAULT_PREFIX = "price_default_"
MAX_LINES = 50
MAX_QUANTITY = 100_000
REMARKS_MAX_LENGTH = 500  # matches orders.services.STAFF_REMARKS_MAX_LENGTH
SEARCH_LIMIT = 20
ADDRESS_LIMIT = 10
TOKEN_RE = re.compile(r"^[0-9a-f]{32}\Z")

MSG_PIN = "Enter the map pin as latitude, longitude (e.g. 28.4595, 77.0266)."
MSG_PHONE = "Enter a valid 10-digit mobile number."
MSG_REQUIRED = "This field is required."
SAVED_LIMIT = 10

# Service error keys -> the form field that shows them ("address.lat" -> the pin field).
ADDRESS_FIELDS = ("house", "building_street", "landmark", "area", "city", "state", "pincode")
FIELD_FOR_KEY = {
    "store": "store",
    "customer_phone": "customer_phone",
    "customer_name": "customer_name",
    "fulfilment": "fulfilment",
    "payment_mode": "payment_mode",
    "address": "address",
    "rider": "rider",
    "vehicle_number": "vehicle_number",
    "driver_name": "driver_name",
    "driver_phone": "driver_phone",
    "saved_customer": "saved_customer",
    "remarks": "remarks",
    "address.lat": "pin",
    "address.lng": "pin",
    **{f"address.{name}": name for name in ADDRESS_FIELDS},
}
LINES_KEY = "lines"


def new_token() -> str:
    return secrets.token_hex(16)


def _text(label: str, *, required: bool = False, max_length: int = 120, **attrs) -> forms.Field:
    return forms.CharField(
        label=label,
        required=required,
        max_length=max_length,
        widget=UnfoldAdminTextInputWidget(attrs=attrs),
    )


class NewOrderForm(forms.Form):
    """What staff type. Only shape checks here; the service is the authority (it re-checks the
    store scope, the customer, stock, minimums, serviceability, COD and the total)."""

    store = forms.TypedChoiceField(label="Store", coerce=int, widget=UnfoldAdminSelectWidget)
    # Required unless a saved customer is picked (`clean`); the template marks them.
    customer_phone = _text("Customer mobile", max_length=20, inputmode="tel", autocomplete="off")
    customer_name = _text("Customer name", autocomplete="off")
    # Customer ledger (DL-88): a saved customer of the store (`orders.customer_book`) instead of
    # the phone; the service checks it is an active one of this store.
    saved_customer = forms.IntegerField(required=False, min_value=1, widget=forms.HiddenInput)
    save_customer = forms.BooleanField(
        label="Save this customer for next time", required=False, initial=True
    )
    # Optional remarks, saved as the order's instructions note (trimmed; blank is fine).
    remarks = forms.CharField(
        label="Remarks",
        required=False,
        max_length=REMARKS_MAX_LENGTH,
        widget=UnfoldAdminTextareaWidget(
            attrs={
                "rows": 2,
                "maxlength": REMARKS_MAX_LENGTH,
                "placeholder": "Anything to note about this order (optional)",
                "data-testid": "order-remarks",
            }
        ),
    )
    fulfilment = forms.ChoiceField(
        label="Assign a rider?",
        choices=((SELF, "No: store sale (customer takes it at the store)"), (RIDER, "Yes")),
        initial=SELF,
        widget=forms.RadioSelect,
    )
    payment_mode = forms.ChoiceField(
        label="Customer pays",
        choices=((CASH, "Cash"), (UPI, "UPI at the store"), (PAY_LATER, "Pay later")),
        required=False,
        initial=CASH,
        widget=forms.RadioSelect,
    )
    address = forms.CharField(required=False, widget=forms.HiddenInput)  # id, or "new"
    house = _text("House / flat / floor")
    building_street = _text("Building and street", max_length=200)
    landmark = _text("Landmark")
    area = _text("Area")
    city = _text("City", max_length=80)
    state = _text("State", max_length=80)
    pincode = _text("Pincode", max_length=6, inputmode="numeric")
    pin = _text(
        "Map pin (latitude, longitude)",
        max_length=60,
        placeholder="28.4595, 77.0266",
    )
    # Checked by the service (manual assign): a rider who went offline is refused there.
    rider = forms.IntegerField(required=False, min_value=1, widget=forms.HiddenInput)
    expected_total = forms.DecimalField(
        required=False, max_digits=12, decimal_places=2, widget=forms.HiddenInput
    )
    token = forms.CharField(widget=forms.HiddenInput)
    # Optional vehicle details (08 §2.2); the service trims and checks the phone.
    vehicle_number = _text("Vehicle number", max_length=20, autocomplete="off")
    driver_name = _text("Driver name", max_length=100, autocomplete="off")
    driver_phone = _text("Driver mobile", max_length=20, inputmode="tel", autocomplete="off")
    # 08 §2.2 "remove offer": the checkbox sits next to the bill (lines partial), shown only to
    # staff who may set custom prices; the service checks the permission again.
    remove_offer = forms.BooleanField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        stores = list(visible_stores(user).filter(is_active=True).order_by("code"))
        self.stores = stores
        self.fields["store"].choices = [(s.pk, f"{s.code} {s.name}") for s in stores]
        if len(stores) == 1:
            self.fields["store"].initial = stores[0].pk
        self.fields[
            "pin"
        ].help_text = "In Google Maps, right-click the place and click the numbers to copy them."

    def clean_token(self) -> str:
        token = self.cleaned_data["token"]
        if not TOKEN_RE.match(token):
            raise ValidationError("Reload the page and try again.")
        return token

    def clean_pin(self) -> tuple[float, float] | None:
        value = (self.cleaned_data.get("pin") or "").strip()
        if not value:
            return None
        parts = [part for part in re.split(r"[,\s]+", value) if part]
        try:
            lat, lng = (float(part) for part in parts)
        except ValueError:
            raise ValidationError(MSG_PIN) from None
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            raise ValidationError(MSG_PIN)
        return lat, lng

    def clean(self):
        data = super().clean()
        if not data.get("saved_customer"):
            for name in ("customer_phone", "customer_name"):
                if name not in self.errors and not (data.get(name) or "").strip():
                    self.add_error(name, MSG_REQUIRED)
        if data.get("fulfilment") == SELF:  # the address fields are hidden and unused
            for name in ("pin", "rider"):
                self.errors.pop(name, None)
        return data

    def new_address(self) -> dict:
        """The typed address as the Address API fields (the service validates and saves it)."""
        data = self.cleaned_data
        address = {name: data.get(name) or "" for name in ADDRESS_FIELDS}
        address["label"] = "other"
        address["receiver_name"] = data.get("customer_name") or ""
        pin = data.get("pin")
        if pin is not None:
            address["lat"], address["lng"] = pin
        return address

    def service_kwargs(self, lines: list[dict]) -> dict:
        """The `place_staff_order` keyword arguments for the chosen fulfilment: a store sale
        sends a payment mode only; a rider order an address (saved id or typed) and the rider."""
        data = self.cleaned_data
        kwargs = {
            "customer_phone": data.get("customer_phone") or "",
            "customer_name": data.get("customer_name") or "",
            "save_customer": bool(data.get("save_customer")),
            "lines": lines,
            "fulfilment": data["fulfilment"],
            "expected_grand_total": data.get("expected_total"),
            "idempotency_key": data["token"],
            "vehicle_number": data.get("vehicle_number") or "",
            "driver_name": data.get("driver_name") or "",
            "driver_phone": data.get("driver_phone") or "",
            "remarks": data.get("remarks") or "",
        }
        if data.get("remove_offer"):
            kwargs["remove_offer"] = True
        if data.get("saved_customer"):
            kwargs["saved_customer_id"] = data["saved_customer"]
            kwargs["save_customer"] = True
            del kwargs["customer_phone"]
        if data["fulfilment"] == SELF:
            kwargs["payment_mode"] = data.get("payment_mode") or None
            return kwargs
        # A rider order is cash on delivery, or pay later (08 §2.2).
        if data.get("payment_mode") == PAY_LATER:
            kwargs["payment_mode"] = PAY_LATER
        choice = data.get("address") or ""
        if choice == NEW_ADDRESS:
            kwargs["new_address"] = self.new_address()
        elif choice.isascii() and choice.isdigit():
            kwargs["address_id"] = int(choice)
        kwargs["rider_id"] = data.get("rider")
        return kwargs

    def add_service_errors(self, fields: dict, message: str) -> list[str]:
        """Put the service's errors next to their fields. Returns the line errors (shown above
        the products) and adds anything else as a form error."""
        line_errors: list[str] = []
        if not fields:
            self.add_error(None, message)
            return line_errors
        for key, messages in fields.items():
            if key == LINES_KEY:
                line_errors.extend(messages)
                continue
            name = FIELD_FOR_KEY.get(key)
            for text in messages:
                self.add_error(name if name in self.fields else None, text)
        return line_errors


def complete_message(order) -> str:
    """T15 toast / message: a pay-later order handed over without money stays pending."""
    from apps.orders.choices import STAFF_DUE_STATUSES

    if getattr(order, "payment_status", None) in STAFF_DUE_STATUSES:
        return f"Order {order.order_number} completed: handed over, money still due (pay later)."
    return f"Order {order.order_number} completed: handed over and paid at the store."


# --------------------------------------------------------------------------- lines


def wants_no_offer(data) -> bool:
    """The posted "Remove offer" checkbox (value "1")."""
    return (data.get("remove_offer") or "") in ("1", "on", "true", "True")


def parse_lines(data, *, add: str | None = None, minus: str | None = None) -> list[dict]:
    """`qty_<variant id>` fields as service lines (positive quantities only, at most
    `MAX_LINES`), with `add` / `minus` (a variant id) applied for the + / - buttons. A line
    whose `price_<id>` differs from its `price_default_<id>` carries it as `unit_price` (the
    service checks the permission and the MRP)."""
    quantities: dict[int, int] = {}
    for key in data:
        if not key.startswith(LINE_PREFIX):
            continue
        variant_id = _int(key[len(LINE_PREFIX) :])
        quantity = _int(data.get(key))
        if variant_id is None or quantity is None:
            continue
        quantities[variant_id] = min(quantity, MAX_QUANTITY)
    for raw, step in ((add, 1), (minus, -1)):
        variant_id = _int(raw)
        if variant_id is not None:
            quantities[variant_id] = min(max(quantities.get(variant_id, 0) + step, 0), MAX_QUANTITY)
    prices = typed_prices(data)
    lines = []
    for variant_id, quantity in quantities.items():
        if quantity <= 0:
            continue
        line = {"variant_id": variant_id, "quantity": quantity}
        if variant_id in prices:
            line["unit_price"] = prices[variant_id]
        lines.append(line)
    return lines[:MAX_LINES]


def typed_prices(data) -> dict[int, str]:
    """Variant id -> the typed unit price (raw text, at most 20 characters), only where it
    differs from the price the input was prefilled with."""
    prices: dict[int, str] = {}
    for key in data:
        if not key.startswith(PRICE_PREFIX) or key.startswith(PRICE_DEFAULT_PREFIX):
            continue
        variant_id = _int(key[len(PRICE_PREFIX) :])
        value = str(data.get(key) or "").strip()[:20]
        if variant_id is None or not value:
            continue
        default = str(data.get(f"{PRICE_DEFAULT_PREFIX}{variant_id}") or "").strip()
        if default and _same_amount(value, default):
            continue
        prices[variant_id] = value
    return prices


def _same_amount(a: str, b: str) -> bool:
    try:
        return Decimal(a) == Decimal(b)
    except InvalidOperation:
        return False


def _int(value) -> int | None:
    text = str(value if value is not None else "").strip()
    if not text or not text.isascii() or not text.isdigit() or len(text) > 12:
        return None
    return int(text)


def parse_total(value) -> Decimal | None:
    try:
        return Decimal(str(value)) if value not in (None, "") else None
    except InvalidOperation:
        return None


# --------------------------------------------------------------------------- selectors


def store_for(user, store_id) -> object | None:
    """One of the user's active stores, or None (never fetch, then check)."""
    store_id = _int(store_id)
    if store_id is None:
        return None
    return visible_stores(user).filter(pk=store_id, is_active=True).first()


@dataclass
class ProductHit:
    variant_id: int
    product: str
    variant: str
    sku: str
    units_free: int  # on hand less reserved (units, display only)


def search_products(store, query: str, limit: int = SEARCH_LIMIT) -> list[ProductHit]:
    """The store's sellable variants matching `query` (product name, size or SKU)."""
    from apps.inventory.models import StoreInventory

    rows = StoreInventory.objects.filter(
        store=store,
        is_available=True,
        variant__is_active=True,
        variant__product__is_active=True,
    )
    query = " ".join((query or "").split())[:60]
    if query:
        rows = rows.filter(
            Q(variant__product__name__icontains=query)
            | Q(variant__name__icontains=query)
            | Q(variant__sku__icontains=query)
        )
    rows = rows.annotate(units_free=F("on_hand") - F("reserved")).order_by(
        "variant__product__name", "variant__sort_order", "variant_id"
    )
    rows = rows.values(
        "variant_id",
        "variant__product__name",
        "variant__name",
        "variant__sku",
        "units_free",
    )[:limit]
    return [
        ProductHit(
            variant_id=row["variant_id"],
            product=row["variant__product__name"],
            variant=row["variant__name"],
            sku=row["variant__sku"],
            units_free=max(row["units_free"], 0),
        )
        for row in rows
    ]


@dataclass
class CustomerLookup:
    phone_ok: bool
    customer: object | None = None
    label: str = ""
    addresses: list = None  # [(id, [lines])]
    saved: object | None = None  # the picked saved customer (`StaffCustomer`)
    default_address_id: int | None = None


def lookup_customer(user, phone: str) -> CustomerLookup:
    """The customer with this login phone (customers only) and their saved addresses, shown
    in full or masked by the viewer's PII level."""
    from apps.accounts.models import User
    from apps.accounts.services.addresses import live_addresses
    from apps.accounts.services.customers import normalise_mobile

    try:
        phone = normalise_mobile(phone)
    except ValidationError:
        return CustomerLookup(phone_ok=False, addresses=[])
    customer = User.objects.filter(phone=phone, is_staff=False, is_superuser=False).first()
    if customer is None:
        return CustomerLookup(phone_ok=True, addresses=[])
    full = can_view_full_phone(user)
    rows = live_addresses(customer).order_by("-is_default", "-pk")[:ADDRESS_LIMIT]
    addresses = [(address.pk, address_lines(_snapshot(address), full=full)) for address in rows]
    return CustomerLookup(
        phone_ok=True,
        customer=customer,
        label=customer_label(customer, full=full),
        addresses=addresses,
    )


def lookup_saved(user, store, saved_id) -> CustomerLookup | None:
    """The picked saved customer (an active one of `store`, in the user's stores) with their
    saved addresses, or None (unknown, switched off or another store's: never trusted)."""
    from apps.accounts.services.addresses import live_addresses
    from apps.orders import customer_book

    saved_id = _int(saved_id)
    if store is None or saved_id is None:
        return None
    saved = customer_book.saved_customers(user, store=store).filter(pk=saved_id).first()
    if saved is None:
        return None
    full = can_view_full_phone(user)
    rows = live_addresses(saved.user).order_by("-is_default", "-pk")[:ADDRESS_LIMIT]
    return CustomerLookup(
        phone_ok=True,
        customer=saved.user,
        label=saved_label(saved, full=full),
        addresses=[(a.pk, address_lines(_snapshot(a), full=full)) for a in rows],
        saved=saved,
        default_address_id=customer_book.default_address_id(saved),
    )


def saved_label(saved, *, full: bool) -> str:
    """ "Asha Verma (Verma Stores), +91 XXXXXX2233": the saved name, business and phone."""
    from apps.ops_console.pii import mask_phone

    name = saved.name if not saved.business_name else f"{saved.name} ({saved.business_name})"
    phone = saved.user.phone if full else mask_phone(saved.user.phone)
    return f"{name}, {phone}" if phone else name


def search_saved(user, store, query: str) -> list:
    """Saved customers of `store` matching `query` (name, business; phone digits only for
    roles that see full phones, so a search never reveals masked digits)."""
    from apps.orders import customer_book

    if store is None:
        return []
    query = " ".join((query or "").split())[:60]
    if not can_view_full_phone(user):
        query = "".join(ch for ch in query if not ch.isdigit()).strip()
    if not query:
        return []
    full = can_view_full_phone(user)
    rows = customer_book.saved_customers(user, store=store, q=query)[:SAVED_LIMIT]
    return [(row, saved_label(row, full=full)) for row in rows]


def _snapshot(address) -> dict:
    keys = ("receiver_name", "receiver_phone", *ADDRESS_FIELDS)
    return {key: getattr(address, key, "") for key in keys}


@dataclass
class RiderChoice:
    rider: object
    km: float | None

    @property
    def label(self) -> str:
        name = (self.rider.full_name or "").strip() or f"Rider {self.rider.pk}"
        return f"{name} ({self.km} km from the store)" if self.km is not None else name


def free_riders(user, store) -> list[RiderChoice]:
    """Online riders of `store` with no delivery and no pending offer, nearest first. Empty
    for staff who may not dispatch (05 §3 "Manual dispatch")."""
    if store is None or not capabilities.allowed(user, capabilities.DISPATCH):
        return []
    from apps.ops_console.dispatch import online_riders

    rows = [
        RiderChoice(row.rider, row.km)
        for row in online_riders(user, store.pk)
        if row.task is None and not row.pending_offer
    ]
    return sorted(rows, key=lambda row: (row.km is None, row.km or 0, row.rider.pk))
