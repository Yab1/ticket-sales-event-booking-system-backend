from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.models import BaseModel


class EventScannerAssignment(BaseModel):
    event = models.ForeignKey(
        "ticketing.Event",
        on_delete=models.PROTECT,
        related_name="scanner_assignments",
    )
    scanner_account = models.ForeignKey(
        "ticketing.ScannerAccount",
        on_delete=models.PROTECT,
        related_name="event_assignments",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scanner_assignments_created",
    )

    class Meta:
        verbose_name = _("Event scanner assignment")
        verbose_name_plural = _("Event scanner assignments")
        constraints = [
            models.UniqueConstraint(
                fields=["event", "scanner_account"],
                name="ticketing_eventscanner_event_account_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.event_id}:{self.scanner_account_id}"
