from django.urls import path

from apps.analytics import views

urlpatterns = [
    path("events/", views.AppEventBatchView.as_view(), name="app-events"),
]
