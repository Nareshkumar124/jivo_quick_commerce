"""Shared answers for Ops Console buttons and forms (one place, used by every *_views module).

- HTMX: success is 204 + `HX-Trigger` (a toast, and `ops:refresh` so the polled region reloads
  at once); a refusal is the status with the message in `X-Ops-Message` for the toast.
- A plain (non-HTMX) POST is redirected to `back` with a Django message, so every button also
  works without JavaScript.
"""

import json
from urllib.parse import quote

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect

from apps.ops_console import order_actions
from apps.ops_console.access import is_htmx

MESSAGE_HEADER = "X-Ops-Message"

TONE_LEVEL = {
    "success": messages.SUCCESS,
    "info": messages.INFO,
    "warning": messages.WARNING,
}


def done(request, message: str, back: str, tone: str = "success") -> HttpResponse:
    if is_htmx(request):
        response = HttpResponse(status=204)
        response["HX-Trigger"] = json.dumps(
            {"ops:toast": {"message": message, "tone": tone}, "ops:refresh": True}
        )
        return response
    messages.add_message(request, TONE_LEVEL[tone], message)
    return redirect(back)


def refused(request, message: str, status: int, back: str) -> HttpResponse:
    if is_htmx(request):
        response = HttpResponse(message, status=status, content_type="text/plain")
        # Header values must be latin-1: percent-encode, ops.js decodes.
        response[MESSAGE_HEADER] = quote(message)
        return response
    messages.error(request, message)
    return redirect(back)


def form_message(form) -> str:
    return " ".join(str(error) for errors in form.errors.values() for error in errors)


def run(request, back: str, call, success) -> HttpResponse:
    """Run the service call; `success` is the toast text, or a function of the call's result.
    Refusals: 501 (service not on this branch) or the `ActionRefused` status."""
    try:
        result = call()
    except order_actions.ActionUnavailable:
        return refused(request, order_actions.MSG_UNAVAILABLE, 501, back)
    except order_actions.ActionRefused as refusal:
        return refused(request, refusal.message, refusal.status, back)
    return done(request, success(result) if callable(success) else success, back)
