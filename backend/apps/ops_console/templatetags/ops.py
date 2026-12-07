"""Template helpers for the Ops Console and admin templates: `{% load ops %}`."""

from django import template

from apps.ops_console import pii, status

register = template.Library()


@register.filter
def phone_for(phone, user) -> str:
    """`{{ customer.phone|phone_for:request.user }}`: full or masked per the PII policy."""
    return pii.display_phone(user, phone)


@register.inclusion_tag("ops/components/status_badge.html")
def status_badge(kind: str, code: str | None, size: str = "") -> dict:
    """`{% status_badge "order" order.status %}`: label and colour from `status.BADGES`."""
    return {"badge": status.badge_for(kind, code), "size": size}


@register.filter
def inr(value) -> str:
    """`{{ order.grand_total|inr }}`: "₹1,299.00" (display only, `money.inr`)."""
    from apps.ops_console.money import inr as format_inr

    return format_inr(value)


@register.filter
def iso(moment) -> str:
    """`{{ order.placed_at|iso }}`: ISO 8601 in UTC for `data-*` attributes read by scripts."""
    if not moment:
        return ""
    from datetime import UTC

    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


@register.filter
def ist_when(moment) -> str:
    """`{{ order.eta_at|ist_when }}`: "Tue 8 Dec, 14:30" in IST (`dates.ist_when`)."""
    from apps.ops_console.dates import ist_when as format_when

    return format_when(moment)


@register.filter
def eta_input(moment) -> str:
    """`{{ order.eta_at|eta_input }}`: the IST value of a datetime-local input."""
    from apps.ops_console.forms import eta_input_value

    return eta_input_value(moment)


@register.filter
def minutes_since(moment, now) -> int:
    """Whole minutes between `moment` and `now` (the server-rendered age; scripts tick it)."""
    if not moment or not now:
        return 0
    return max(int((now - moment).total_seconds() // 60), 0)


@register.inclusion_tag("ops/components/sla_badge.html")
def sla_badge(timer, now=None) -> dict:
    """`{% sla_badge ticket.timer console.generated_at %}`: DUE SOON / LATE badge plus the time
    text (design/system/components/ops-alert-banner-and-sla-badges.md, Part B)."""
    from apps.ops_console import sla

    return {
        "timer": timer,
        "label": sla.BADGE_LABELS.get(timer.tone, ""),
        "icon": sla.BADGE_ICONS.get(timer.tone, "timer"),
        "text": sla.time_text(timer, now),
        "aria": sla.aria_text(timer, now),
    }


@register.filter
def signed_inr(value) -> str:
    """`{{ row.net_profit|signed_inr }}`: like `inr`, a negative amount in red (display only)."""
    from decimal import Decimal, InvalidOperation

    from django.utils.html import format_html

    from apps.ops_console.money import inr as format_inr

    text = format_inr(value)
    try:
        negative = value is not None and value != "" and Decimal(value) < 0
    except (InvalidOperation, TypeError, ValueError):
        negative = False
    if negative:
        return format_html('<span class="ops-tone-danger" data-negative="1">{}</span>', text)
    return text


@register.filter
def pct(value) -> str:
    """`{{ row.gross_margin_pct|pct }}`: "12.50%", or "-" when the service gives none."""
    if value is None or value == "":
        return "-"
    return f"{value}%"
