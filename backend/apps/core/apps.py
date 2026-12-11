from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "apps.core"
    label = "core"
    verbose_name = "Core"

    def ready(self) -> None:
        from apps.core import (  # noqa: F401 - register the system checks
            checks,  # core.W002, core.W003
            staticfiles,  # core.W001
        )
