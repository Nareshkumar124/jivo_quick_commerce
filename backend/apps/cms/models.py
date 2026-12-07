from django.core.validators import (
    MaxLengthValidator,
    MaxValueValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models

from apps.accounts.choices import AppName, LoginMethodSetting, Platform
from apps.core.models import TimeStampedModel

SINGLETON_ID = 1
# 08 §8: the default delivery promise (24 hours) and the longest one the admin may set (7 days).
DEFAULT_DELIVERY_PROMISE_MINUTES = 24 * 60
MAX_DELIVERY_PROMISE_MINUTES = 7 * 24 * 60

release_version_validator = RegexValidator(
    regex=r"^[0-9]{1,5}(\.[0-9]{1,5}){0,3}$", message='Enter a version such as "1.4.0".'
)


# Customer app Home screen texts (2026-12-02): each is optional; blank means the app shows its own
# built-in (translated) text. Plain text only, kept short so it fits the Home layout.
_plain_text = RegexValidator(
    regex=r"<\s*[a-zA-Z/!]",
    inverse_match=True,
    message="Plain text only: the apps show this as text, so remove the HTML tags.",
)
# field name -> (API key, max length, app default shown when blank)
HOME_TEXT_FIELDS = {
    "home_headline": ("headline", 60, "Pure water at your door"),
    "home_search_hint": ("search_hint", 40, "Search water"),
    "home_refer_eyebrow": ("refer_eyebrow", 30, "Refer a friend"),
    "home_refer_title": ("refer_title", 60, "You both get <reward>"),
    "home_refer_subtitle": ("refer_subtitle", 80, "When your friend's first order is delivered"),
    "home_refer_button": ("refer_button", 20, "Invite now"),
    "home_your_usual_label": ("your_usual_label", 30, "Your usual"),
    "home_all_products_title": ("all_products_title", 40, "All products"),
    "home_trust_delivery": ("trust_delivery", 30, "<N>-min delivery / Quick delivery"),
    "home_trust_tracking": ("trust_tracking", 30, "Live order tracking"),
    "home_trust_cod": ("trust_cod", 30, "Cash on delivery"),
}


def _home_text_field(name: str) -> models.CharField:
    _, max_length, default = HOME_TEXT_FIELDS[name]
    return models.CharField(
        max_length=max_length,
        blank=True,
        default="",
        validators=[_plain_text],
        help_text=f'Leave blank for the app default: "{default}".',
    )


class AppConfig(TimeStampedModel):
    """Global app configuration (07 §2.9), a single row edited in the admin.

    Served by `GET /api/v1/config/app/` and used by the force-update / maintenance guard.
    Per app+platform versions live in `AppVersionPolicy` rows.
    """

    maintenance = models.BooleanField(
        default=False, help_text="Apps show the maintenance screen; the API answers 503."
    )
    maintenance_message = models.TextField(blank=True)
    support_phone = models.CharField(max_length=20, blank=True)
    support_email = models.EmailField(default="support@jivo.in")
    terms_url = models.URLField(default="https://jivo.in/terms")
    privacy_url = models.URLField(default="https://jivo.in/privacy")
    refund_url = models.URLField(default="https://jivo.in/refund-policy")
    terms_version = models.CharField(
        max_length=32,
        default="2026-11-01",
        help_text="Current Terms & Privacy version. Apps send it on login (DPDP consent).",
    )
    payment_window_minutes = models.PositiveSmallIntegerField(
        default=15,
        validators=[MinValueValidator(5), MaxValueValidator(60)],
        help_text=(
            "Minutes an online order waits for payment before it fails and its stock is "
            "released (01 §5, 08 T4). Applies to orders placed after a change."
        ),
    )
    # Delivery promise (08 §8, owner request 2026-12-07): every order is promised `placed_at`
    # + this window (`Order.eta_at`); store staff may change an order's time before pickup
    # (`orders.store_ops.set_eta`). Also the serviceability promise on the customer home.
    delivery_promise_minutes = models.PositiveIntegerField(
        default=DEFAULT_DELIVERY_PROMISE_MINUTES,
        validators=[MinValueValidator(10), MaxValueValidator(MAX_DELIVERY_PROMISE_MINUTES)],
        help_text=(
            "Promised delivery time shown to customers, in minutes from placement (1440 = 24 "
            "hours). Applies to orders placed after a change; staff can still change one "
            "order's time before rider pickup."
        ),
    )
    # Rider location (04 §3, api-requests #2): upload ("interval") and sampling periods while on
    # a task ("active") and while online and idle, and the largest batch the server accepts.
    rider_location_active_interval_seconds = models.PositiveSmallIntegerField(
        default=10, validators=[MinValueValidator(5), MaxValueValidator(60)]
    )
    rider_location_idle_interval_seconds = models.PositiveSmallIntegerField(
        default=30, validators=[MinValueValidator(10), MaxValueValidator(300)]
    )
    rider_location_active_sample_seconds = models.PositiveSmallIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(60)],
        help_text="How often the rider app takes a GPS fix on a task (<= the upload interval).",
    )
    rider_location_idle_sample_seconds = models.PositiveSmallIntegerField(
        default=30,
        validators=[MinValueValidator(5), MaxValueValidator(300)],
        help_text="How often the rider app takes a GPS fix while idle (<= the upload interval).",
    )
    rider_location_max_batch = models.PositiveSmallIntegerField(
        default=50,
        validators=[MinValueValidator(10), MaxValueValidator(200)],
        help_text="Most points the app may send in one `POST /rider/locations/` request.",
    )
    # Login methods per app (2026-11-28): phone OTP, email OTP or both (the user picks). Read by
    # `GET /auth/methods/` and enforced by the OTP endpoints. Change through
    # `apps.cms.services.set_login_methods` (audited) or the admin.
    customer_login_methods = models.CharField(
        max_length=8,
        choices=LoginMethodSetting.choices,
        default=LoginMethodSetting.PHONE,
        help_text="How customers sign in to the customer app.",
    )
    rider_login_methods = models.CharField(
        max_length=8,
        choices=LoginMethodSetting.choices,
        default=LoginMethodSetting.PHONE,
        help_text=(
            "How riders sign in to the rider app. Email works only for an existing rider whose "
            "verified email is on file."
        ),
    )
    feature_flags = models.JSONField(
        default=dict, blank=True, help_text='Name -> true/false, e.g. {"new_home": true}.'
    )
    # Customer app Home texts (HOME_TEXT_FIELDS): blank = the app's built-in text.
    home_headline = _home_text_field("home_headline")
    home_search_hint = _home_text_field("home_search_hint")
    home_refer_eyebrow = _home_text_field("home_refer_eyebrow")
    home_refer_title = _home_text_field("home_refer_title")
    home_refer_subtitle = _home_text_field("home_refer_subtitle")
    home_refer_button = _home_text_field("home_refer_button")
    home_your_usual_label = _home_text_field("home_your_usual_label")
    home_all_products_title = _home_text_field("home_all_products_title")
    home_trust_delivery = _home_text_field("home_trust_delivery")
    home_trust_tracking = _home_text_field("home_trust_tracking")
    home_trust_cod = _home_text_field("home_trust_cod")

    class Meta:
        verbose_name = "app configuration"
        verbose_name_plural = "app configuration"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(id=SINGLETON_ID), name="cms_appconfig_singleton"
            )
        ]

    def __str__(self) -> str:
        return "App configuration"

    def clean(self) -> None:
        super().clean()
        from django.core.exceptions import ValidationError

        errors = {}
        if self.rider_location_active_sample_seconds > self.rider_location_active_interval_seconds:
            errors["rider_location_active_sample_seconds"] = (
                "Must not be longer than the active upload interval."
            )
        if self.rider_location_idle_sample_seconds > self.rider_location_idle_interval_seconds:
            errors["rider_location_idle_sample_seconds"] = (
                "Must not be longer than the idle upload interval."
            )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs) -> None:
        self.pk = SINGLETON_ID
        if self._state.adding:
            # Saving a new instance while the row exists updates that row (keep created_at).
            created_at = (
                AppConfig.objects.filter(pk=SINGLETON_ID)
                .values_list("created_at", flat=True)
                .first()
            )
            if created_at is not None:
                self.created_at = created_at
                self._state.adding = False
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "AppConfig":
        config, _ = cls.objects.get_or_create(pk=SINGLETON_ID)
        return config


class AppVersionPolicy(TimeStampedModel):
    """Force-update policy for one app on one platform (03 §2.1, 04 §2.1)."""

    config = models.ForeignKey(AppConfig, on_delete=models.CASCADE, related_name="versions")
    app = models.CharField(max_length=16, choices=AppName.choices)
    platform = models.CharField(max_length=16, choices=Platform.choices)
    min_supported_version = models.CharField(
        max_length=32,
        validators=[release_version_validator],
        help_text="Older apps get 426 APP_UPDATE_REQUIRED and a blocking update screen.",
    )
    latest_version = models.CharField(
        max_length=32,
        validators=[release_version_validator],
        help_text="Older apps get a dismissible update prompt.",
    )
    store_url = models.URLField()

    class Meta:
        verbose_name = "app version policy"
        verbose_name_plural = "app version policies"
        constraints = [
            models.UniqueConstraint(fields=["app", "platform"], name="cms_version_app_platform")
        ]

    def __str__(self) -> str:
        return f"{self.app} / {self.platform}"


# --------------------------------------------------------------------------- P7: pages and FAQs

PAGE_SLUGS = (
    "about",
    "terms",
    "privacy",
    "refund-policy",
    # Phase 7 rider app (api-requests): partner agreement and the background-location
    # prominent disclosure (Play policy, 09).
    "rider-agreement",
    "rider-location-disclosure",
    # Launch (2026-11-28): docs/legal/policies.md, loaded by `manage.py load_legal_pages`.
    "delivery-policy",
    "contact",
    "delete-account",
)
FAQ_ANSWER_MAX_LENGTH = 2000

_html_tag = _plain_text


class Page(TimeStampedModel):
    """A static page served by `GET /api/v1/pages/{slug}/` (07 §2.9, 03 §2.11).

    `body_html` is sanitised to the allow-list in `apps.cms.html` on every save, so whatever the
    admin's rich-text editor sends, only safe markup is stored and served.
    """

    slug = models.SlugField(
        max_length=60,
        unique=True,
        help_text="URL name the apps ask for: about, terms, privacy, refund-policy.",
    )
    title = models.CharField(max_length=120)
    body_html = models.TextField(
        help_text=(
            "Headings, paragraphs, lists, quotes, bold/italic and https/mailto/tel links only. "
            "Anything else is removed when the page is saved."
        )
    )
    is_published = models.BooleanField(
        default=True, help_text="Unpublished pages answer 404 in the apps."
    )

    class Meta:
        ordering = ["slug"]

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs) -> None:
        from apps.cms.html import sanitize_html

        self.body_html = sanitize_html(self.body_html)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "body_html" not in update_fields:
            kwargs["update_fields"] = [*update_fields, "body_html"]
        super().save(*args, **kwargs)


class FAQ(TimeStampedModel):
    """One question and answer for an app's help screen (07 §2.9).

    The apps group entries by `category`, in display order: categories by their smallest
    `sort_order`, entries by `sort_order`.
    """

    app = models.CharField(max_length=16, choices=AppName.choices)
    category = models.CharField(
        max_length=60, help_text='Heading shown in the app, e.g. "Orders", "Payments & refunds".'
    )
    question = models.CharField(max_length=300, validators=[_html_tag])
    answer = models.TextField(
        validators=[
            _html_tag,
            MaxLengthValidator(FAQ_ANSWER_MAX_LENGTH),
        ],
        help_text="Plain text (no HTML). Line breaks are kept.",
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"
        ordering = ["app", "sort_order", "id"]
        indexes = [
            models.Index(fields=["app", "is_active", "sort_order"], name="cms_faq_app_order")
        ]

    def __str__(self) -> str:
        return self.question
