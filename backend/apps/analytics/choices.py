"""Fixed whitelists for first-party app events (customer funnel, 2026-12-24)."""

from django.db import models


class EventName(models.TextChoices):
    APP_OPEN = "app_open", "App opened"
    LOGIN_VIEW = "login_view", "Login screen"
    OTP_REQUESTED = "otp_requested", "OTP requested"
    OTP_VERIFIED = "otp_verified", "OTP verified"
    LOCATION_VIEW = "location_view", "Location screen"
    SERVICEABILITY_OK = "serviceability_ok", "Location served"
    SERVICEABILITY_FAIL = "serviceability_fail", "Location not served"
    HOME_VIEW = "home_view", "Home screen"
    CATEGORY_VIEW = "category_view", "Category screen"
    PRODUCT_VIEW = "product_view", "Product screen"
    SEARCH = "search", "Search"
    ADD_TO_CART = "add_to_cart", "Added to cart"
    REMOVE_FROM_CART = "remove_from_cart", "Removed from cart"
    CART_VIEW = "cart_view", "Cart screen"
    CHECKOUT_VIEW = "checkout_view", "Checkout screen"
    ADDRESS_FORM_VIEW = "address_form_view", "Address form"
    ADDRESS_SAVED = "address_saved", "Address saved"
    PLACE_ORDER_TAP = "place_order_tap", "Place order tapped"
    ORDER_PLACED = "order_placed", "Order placed"
    ORDER_FAILED = "order_failed", "Order failed"
    PAYMENT_STARTED = "payment_started", "Payment started"
    PAYMENT_FAILED = "payment_failed", "Payment failed"
    SCREEN_VIEW = "screen_view", "Screen view"


# The funnel `funnel_report` prints, in order.
FUNNEL_STEPS = (
    EventName.APP_OPEN,
    EventName.HOME_VIEW,
    EventName.PRODUCT_VIEW,
    EventName.ADD_TO_CART,
    EventName.CART_VIEW,
    EventName.CHECKOUT_VIEW,
    EventName.ADDRESS_SAVED,
    EventName.PLACE_ORDER_TAP,
    EventName.ORDER_PLACED,
)

# The only `props` keys kept; any other key is dropped.
ALLOWED_PROPS = (
    "screen",
    "product_id",
    "variant_id",
    "category_id",
    "quantity",
    "query",
    "error_code",
    "order_id",
    "amount",
    "step",
    "reason",
)
