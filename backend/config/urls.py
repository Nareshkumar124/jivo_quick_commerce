from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularJSONAPIView, SpectacularSwaggerView

from apps.cms.web_views import legal_index, legal_page
from apps.core.views import HealthLiveView, HealthReadyView
from apps.referrals import web_views as referral_links

urlpatterns = [
    # Probes (09 §2). No trailing slash, exactly as documented.
    path("health/live", HealthLiveView.as_view(), name="health-live"),
    path("health/ready", HealthReadyView.as_view(), name="health-ready"),
    # OpenAPI (02 §5): JSON schema and Swagger UI. Staff-only outside local.
    path("api/schema/", SpectacularJSONAPIView.as_view(), name="api-schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    path("api/v1/", include("config.api_v1")),
    path("admin/", admin.site.urls),
    path("ops/", include("apps.ops_console.urls")),  # Ops Console (05 §1)
    # Public policy pages (published cms.Page rows as plain HTML, no login).
    path("legal/", legal_index, name="legal-index"),
    path("legal/<slug:slug>/", legal_page, name="legal-page"),
    # Referral share links (2026-12-17): `/r/<CODE>` with or without the trailing slash (no
    # APPEND_SLASH redirect hop), and the App Links / Universal Links files (exact paths).
    re_path(r"^r/(?:(?P<code>[^/]{1,64})/?)?$", referral_links.invite, name="referral-link"),
    path(".well-known/assetlinks.json", referral_links.asset_links, name="well-known-assetlinks"),
    path(
        ".well-known/apple-app-site-association",
        referral_links.apple_app_site_association,
        name="well-known-aasa",
    ),
]

# JSON error envelope for /api/ and /health/ paths when DEBUG is off; HTML elsewhere.
handler404 = "apps.core.views.handler404"
handler500 = "apps.core.views.handler500"
