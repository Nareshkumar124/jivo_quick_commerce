from rest_framework import serializers

from apps.accounts.choices import AppName


class SupportContactsSerializer(serializers.Serializer):
    phone = serializers.CharField(help_text="Support phone, E.164.")
    email = serializers.EmailField()


class PolicyUrlsSerializer(serializers.Serializer):
    terms = serializers.URLField()
    privacy = serializers.URLField()
    refund = serializers.URLField()


class OtpSettingsSerializer(serializers.Serializer):
    length = serializers.IntegerField(help_text="OTP digits (6).")
    resend_after_seconds = serializers.IntegerField(help_text="Resend countdown (30).")


class RiderLocationSettingsSerializer(serializers.Serializer):
    """Rider location tracking periods (04 §3, api-requests #2). Also returned by
    `rider_shift_start`, `rider_locations_create` and `rider_heartbeat`, so a change in the
    panel reaches riders already online; use the latest one received."""

    active_interval_seconds = serializers.IntegerField(
        help_text="Upload a batch this often while on a task (default 10 s, 04 §3)."
    )
    idle_interval_seconds = serializers.IntegerField(
        help_text="Upload a batch this often while online and idle (default 30 s)."
    )
    active_sample_seconds = serializers.IntegerField(
        help_text="Take a GPS fix this often while on a task (default 5 s; <= the upload interval)."
    )
    idle_sample_seconds = serializers.IntegerField(
        help_text="Take a GPS fix this often while idle (default 30 s; <= the upload interval)."
    )
    max_batch = serializers.IntegerField(
        help_text=(
            "Most points per `POST /rider/locations/` (default 50). Buffered points beyond it go "
            "in the next request, oldest first."
        )
    )


def _home_text(help_text: str, max_length: int) -> serializers.CharField:
    return serializers.CharField(
        allow_null=True, max_length=max_length, help_text=f"{help_text} Null: use the app text."
    )


class HomeTextsSerializer(serializers.Serializer):
    """Customer app Home screen texts edited in the admin (2026-12-02). Every key is always
    present; `null` means "show the app's built-in, translated text". Plain text, no HTML."""

    headline = _home_text(
        'Header headline (app default "Pure water at your door"). The app still adds '
        '"in N mins" from the store ETA after it.',
        60,
    )
    search_hint = _home_text('Search bar placeholder (app default "Search water").', 40)
    refer_eyebrow = _home_text('Referral banner small label (app default "Refer a friend").', 30)
    refer_title = _home_text(
        'Referral banner headline. Replaces the app text "You both get <reward>" when set.', 60
    )
    refer_subtitle = _home_text(
        "Referral banner line under the headline (app default \"When your friend's first order "
        'is delivered").',
        80,
    )
    refer_button = _home_text('Referral banner button (app default "Invite now").', 20)
    your_usual_label = _home_text('Label of the last-ordered card (app default "Your usual").', 30)
    all_products_title = _home_text(
        'Title of the all-products section (app default "All products").', 40
    )
    trust_delivery = _home_text(
        'Trust strip, first item. Replaces the app text "<N>-min delivery" / "Quick delivery" '
        "when set.",
        30,
    )
    trust_tracking = _home_text('Trust strip, second item (app default "Live order tracking").', 30)
    trust_cod = _home_text('Trust strip, third item (app default "Cash on delivery").', 30)


class AppConfigSerializer(serializers.Serializer):
    min_supported_version = serializers.CharField(
        allow_null=True,
        help_text=(
            "For the app and platform in X-App-Name / X-Platform; null when those headers are "
            "missing. Below it: blocking update screen."
        ),
    )
    latest_version = serializers.CharField(
        allow_null=True, help_text="Below it: dismissible update prompt. Null without headers."
    )
    store_url = serializers.URLField(
        allow_null=True, help_text="Store page for the update button. Null without headers."
    )
    maintenance = serializers.BooleanField(help_text="True: show the maintenance screen.")
    maintenance_message = serializers.CharField(
        allow_blank=True, help_text="Text for the maintenance screen."
    )
    support = SupportContactsSerializer()
    policy_urls = PolicyUrlsSerializer()
    terms_version = serializers.CharField(
        help_text="Current Terms & Privacy version; send it as `terms_version` on OTP verify."
    )
    otp = OtpSettingsSerializer()
    rider_location = RiderLocationSettingsSerializer()
    feature_flags = serializers.DictField(
        child=serializers.BooleanField(),
        help_text="Named on/off switches. Keys are added per phase; ignore unknown keys.",
    )
    home = HomeTextsSerializer(
        help_text="Customer app Home texts; null values mean use the app's own text."
    )


# --------------------------------------------------------------------------- P7: pages and FAQs


class PageSerializer(serializers.Serializer):
    slug = serializers.CharField(
        help_text="about, terms, privacy, refund-policy, rider-agreement or "
        "rider-location-disclosure."
    )
    title = serializers.CharField()
    html = serializers.CharField(
        help_text=(
            "Sanitised HTML: h1-h6, p, br, ul/ol/li, blockquote, strong/em/b/i and <a href> with "
            "https:, mailto: or tel: only. No attributes other than href, no scripts, styles, "
            "images or relative links. Still render it with the app's own safe HTML parser."
        )
    )
    updated_at = serializers.DateTimeField(help_text="Last edit (UTC).")


class FaqSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    category = serializers.CharField(
        help_text="Group heading. Entries of one category are consecutive in the list."
    )
    question = serializers.CharField()
    answer = serializers.CharField(help_text="Plain text; show as text, never as HTML.")


class FaqQuerySerializer(serializers.Serializer):
    app = serializers.ChoiceField(
        choices=AppName.choices, help_text="Which app's help screen: customer or rider."
    )
