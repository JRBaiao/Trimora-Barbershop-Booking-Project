from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    label = "core"
    verbose_name = "Barbershop settings"

    def ready(self) -> None:
        from . import signals  # noqa: F401  (registers post_migrate handlers)
