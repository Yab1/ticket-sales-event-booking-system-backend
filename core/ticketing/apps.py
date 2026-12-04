from django.apps import AppConfig


class TicketingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core.ticketing"
    verbose_name = "Ticketing"

    def ready(self) -> None:
        from core.ticketing.permissions import register_ticketing_permissions

        register_ticketing_permissions()
