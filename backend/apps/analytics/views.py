"""`POST /api/v1/events/`: first-party app usage events (customer funnel, 2026-12-24).

Public on purpose (the funnel starts before login). A bearer token, when sent, is read without
failing the request: valid -> the events are linked to the user; invalid or expired -> stored
anonymously (never a 401, so an event batch never triggers a token refresh loop).
"""

from drf_spectacular.utils import OpenApiExample, OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics import services
from apps.analytics.choices import EventName
from apps.analytics.serializers import AppEventBatchResultSerializer, AppEventBatchSerializer
from apps.analytics.throttling import AppEventIpThrottle, AppEventThrottle
from apps.core.schema import app_responses, error_response, validation_error
from apps.core.throttling import throttle_user_id
from apps.stores.context import STORE_HEADER, optional_store_id

EXAMPLE_REQUEST = {
    "events": [
        {
            "name": "app_open",
            "device_id": "3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11",
            "session_id": "a1b2c3d4-0000-4000-8000-000000000001",
            "client_ts": "2026-12-24T10:15:00Z",
        },
        {
            "name": "add_to_cart",
            "device_id": "3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11",
            "session_id": "a1b2c3d4-0000-4000-8000-000000000001",
            "props": {"product_id": 12, "variant_id": 34, "quantity": 1, "screen": "home"},
            "client_ts": "2026-12-24T10:15:42Z",
        },
        {
            "name": "order_failed",
            "device_id": "3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11",
            "session_id": "a1b2c3d4-0000-4000-8000-000000000001",
            "props": {"error_code": "NOT_SERVICEABLE", "step": "place_order"},
            "client_ts": "2026-12-24T10:17:03Z",
        },
    ]
}


class AppEventBatchView(APIView):
    authentication_classes: list = []  # the token is read by services, never a 401
    permission_classes = [AllowAny]
    throttle_classes = [AppEventThrottle, AppEventIpThrottle]

    @extend_schema(
        operation_id="events_create",
        tags=["analytics"],
        summary="Send app usage events (batch)",
        description=(
            "First-party usage events for the customer funnel. Queue events on the device and "
            "send them in batches of 1-50 (e.g. every 30 s, on app pause, and after "
            "`order_placed`). Fire and forget: on any error, drop or retry the batch later; "
            "never block the UI.\n\n"
            "**Auth optional.** Works before login. Send the access token when signed in: a "
            "valid token links the events to the user; an invalid or expired one is ignored "
            "(the events are stored anonymously, never 401). `X-Store-Id` is optional: a valid "
            "one links the events to that store, a bad one is ignored.\n\n"
            "**Names:** " + ", ".join(f"`{name}`" for name in EventName.values) + ". "
            "Unknown names are skipped and counted in `skipped`.\n\n"
            "**Privacy:** only the documented `props` keys are kept; never send names, phone "
            "numbers, emails or address text. Events are deleted after 180 days.\n\n"
            "Rate limit: per device (or user) and per IP; 429 `RATE_LIMITED`."
        ),
        auth=[],
        parameters=[
            OpenApiParameter(
                STORE_HEADER,
                int,
                OpenApiParameter.HEADER,
                required=False,
                description="Optional: the store from the serviceability check.",
            )
        ],
        request=AppEventBatchSerializer,
        examples=[OpenApiExample("Batch", value=EXAMPLE_REQUEST, request_only=True)],
        responses=app_responses(
            {
                202: OpenApiResponse(
                    AppEventBatchResultSerializer,
                    description="Batch received.",
                    examples=[
                        OpenApiExample(
                            "Accepted", value={"accepted": 3, "skipped": 0}, response_only=True
                        ),
                        OpenApiExample(
                            "One unknown name",
                            value={"accepted": 2, "skipped": 1},
                            response_only=True,
                        ),
                    ],
                ),
                400: error_response(
                    "The body is not `{events: [...]}` with 1-50 well-formed events.",
                    validation_error(
                        {"events": ["Ensure this field has no more than 50 elements."]},
                        name="Too many events",
                    ),
                    validation_error(
                        {"events": {"0": {"device_id": ["This field is required."]}}},
                        name="Missing device_id",
                    ),
                ),
            }
        ),
    )
    def post(self, request: Request) -> Response:
        body = AppEventBatchSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        result = services.record_events(
            body.validated_data["events"],
            user_id=services.resolve_user_id(throttle_user_id(request)),
            store_id=services.resolve_store_id(optional_store_id(request)),
            client_info=getattr(request, "client_info", None),
        )
        return Response(
            AppEventBatchResultSerializer(
                {"accepted": result.accepted, "skipped": result.skipped}
            ).data,
            status=status.HTTP_202_ACCEPTED,
        )
