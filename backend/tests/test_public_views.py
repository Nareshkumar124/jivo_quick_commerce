"""Code audit 2026-12-10: every DRF view that anyone may call without a login is listed here on
purpose. The default is IsAuthenticated (settings `DEFAULT_PERMISSION_CLASSES`); a new view with
`AllowAny` (or no permission class at all) fails this test until it is reviewed and added."""

from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

# "module.ClassName": why it is public.
PUBLIC_VIEWS = {
    # Load balancer / compose probes.
    "apps.core.views.HealthLiveView": "liveness probe",
    "apps.core.views.HealthReadyView": "readiness probe",
    # Sign-in (no token yet); OTP limits and throttles apply.
    "apps.accounts.views.OtpRequestView": "phone OTP request",
    "apps.accounts.views.OtpVerifyView": "phone OTP verify",
    "apps.accounts.views.LoginMethodsView": "which sign-in methods are on",
    "apps.accounts.views.EmailOtpRequestView": "email OTP request",
    "apps.accounts.views.EmailOtpVerifyView": "email OTP verify",
    "apps.accounts.views.TokenRefreshView": "the refresh token is the credential",
    # Browse before login (03): app config, CMS pages, serviceability, catalog.
    "apps.cms.views.AppConfigView": "min versions, maintenance",
    "apps.cms.views.PageView": "terms / privacy pages",
    "apps.cms.views.FaqListView": "FAQs",
    "apps.stores.views.ServiceabilityView": "is this location served",
    "apps.stores.views.NotifyMeView": "notify me when served",
    "apps.catalog.views.HomeView": "home feed",
    "apps.catalog.views.CategoryTreeView": "categories",
    "apps.catalog.views.ProductListView": "product list",
    "apps.catalog.views.ProductDetailView": "product detail",
    "apps.catalog.views.SearchView": "search",
    "apps.catalog.views.SearchSuggestView": "search suggestions",
    "apps.catalog.views.CollectionDetailView": "collection",
    # 2026-12-24: the funnel starts before login; a token is read, never required.
    "apps.analytics.views.AppEventBatchView": "app usage events (anonymous allowed)",
    # Server to server: authenticated by the HMAC signature, checked before anything else.
    "apps.payments.views.RazorpayWebhookView": "Razorpay webhook (signature verified first)",
}


def _walk(patterns, prefix=""):
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            yield from _walk(pattern.url_patterns, prefix + str(pattern.pattern))
        elif isinstance(pattern, URLPattern):
            yield prefix + str(pattern.pattern), pattern.callback


def drf_views():
    """(route, view class) for every DRF view the URLconf serves."""
    for route, callback in _walk(get_resolver().url_patterns):
        cls = getattr(callback, "cls", None)
        if isinstance(cls, type) and issubclass(cls, APIView):
            yield route, cls


def is_public(cls) -> bool:
    classes = list(cls.permission_classes)
    return not classes or any(isinstance(p, type) and issubclass(p, AllowAny) for p in classes)


def test_public_drf_views_match_the_allow_list():
    found = {}
    for route, cls in drf_views():
        if is_public(cls):
            found.setdefault(f"{cls.__module__}.{cls.__qualname__}", []).append(route)
    unexpected = {name: routes for name, routes in found.items() if name not in PUBLIC_VIEWS}
    missing = sorted(set(PUBLIC_VIEWS) - set(found))
    assert not unexpected, f"New public (AllowAny) views, review and list them: {unexpected}"
    assert not missing, f"Listed as public but no longer public or routed: {missing}"


def test_the_walk_sees_the_api():
    """Guard against a vacuous pass: the walk finds the authenticated API too."""
    names = {f"{cls.__module__}.{cls.__qualname__}" for _route, cls in drf_views()}
    assert len(names) > 50
    assert "apps.payments.views.RazorpayWebhookView" in names
