"""Public referral link pages (2026-12-17): `/r/<code>` and the App Links / Universal Links files.

No login, no database lookup (see `apps.referrals.links`). `/r/<code>`:
- Android browsers: 302 to the Play Store with the install referrer `jivo_ref=<CODE>`.
- Other browsers: a standalone page (inline CSS, one inline script allowed by its CSP hash, no
  external resources except our own logo) with the code, a copy button and the store buttons.
A malformed code is dropped: the store link and the page come without it.
Rate limited by nginx (`location /`, zone jqc_api) like the other public pages.
"""

import base64
import hashlib

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import render
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_safe

from apps.referrals import links

# Copies the code, then (for the App Store button) opens the store. Reads everything from data-*
# attributes, so the script text never changes and its CSP hash is fixed.
COPY_SCRIPT = """
document.querySelectorAll("[data-copy]").forEach(function (button) {
  button.addEventListener("click", function (event) {
    var code = button.getAttribute("data-copy");
    var go = button.getAttribute("data-go");
    var done = function () {
      var note = document.getElementById("copied");
      if (note) { note.hidden = false; }
      if (go) { window.location.href = go; }
    };
    event.preventDefault();
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(code).then(done, function () { fallback(code); done(); });
    } else { fallback(code); done(); }
  });
});
function fallback(code) {
  var area = document.createElement("textarea");
  area.value = code;
  area.setAttribute("readonly", "");
  area.style.position = "absolute";
  area.style.left = "-9999px";
  document.body.appendChild(area);
  area.select();
  try { document.execCommand("copy"); } catch (e) {}
  document.body.removeChild(area);
}
"""
_SCRIPT_HASH = base64.b64encode(hashlib.sha256(COPY_SCRIPT.encode()).digest()).decode()
INVITE_CSP = (
    f"default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{_SCRIPT_HASH}'; "
    "img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
WELL_KNOWN_CACHE = "public, max-age=3600"


def _platform(request: HttpRequest) -> str:
    agent = request.headers.get("User-Agent", "")
    if "Android" in agent:
        return "android"
    if any(device in agent for device in ("iPhone", "iPad", "iPod")):
        return "ios"
    return "other"


def _no_cache(response: HttpResponse) -> HttpResponse:
    # The answer depends on the User-Agent: never shared by caches.
    response["Cache-Control"] = "private, no-cache"
    patch_vary_headers(response, ["User-Agent"])
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex"
    return response


@require_safe
def invite(request: HttpRequest, code: str = "") -> HttpResponse:
    clean = links.clean_code(code)
    platform = _platform(request)
    play_url = links.play_store_url(clean)
    if platform == "android":
        return _no_cache(HttpResponseRedirect(play_url))
    context = {
        "code": clean,
        "platform": platform,
        "play_url": play_url,
        "app_store_url": settings.APP_STORE_URL.strip(),
        "script": COPY_SCRIPT,
    }
    response = render(request, "referrals/invite.html", context)
    response["Content-Security-Policy"] = INVITE_CSP
    return _no_cache(response)


@require_safe
def asset_links(request: HttpRequest) -> JsonResponse:
    response = JsonResponse(links.asset_links(), safe=False)
    response["Cache-Control"] = WELL_KNOWN_CACHE
    return response


@require_safe
def apple_app_site_association(request: HttpRequest) -> JsonResponse:
    response = JsonResponse(links.apple_app_site_association())
    response["Cache-Control"] = WELL_KNOWN_CACHE
    return response
