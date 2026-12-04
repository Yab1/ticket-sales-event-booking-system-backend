from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.models import BaseModel


class TicketCheckIn(BaseModel):
    """One row per ticket. The unique ticket column is the backstop when two scanners race."""

    ticket = models.OneToOneField(
        "ticketing.Ticket",
        on_delete=models.PROTECT,
        related_name="check_in",
    )
    event = models.ForeignKey(
        "ticketing.Event",
        on_delete=models.PROTECT,
        related_name="check_ins",
    )
    scanner_account = models.ForeignKey(
        "ticketing.ScannerAccount",
        on_delete=models.PROTECT,
        related_name="check_ins",
    )
    checked_in_at = models.DateTimeField()

    class Meta:
        verbose_name = _("Ticket check-in")
        verbose_name_plural = _("Ticket check-ins")
        indexes = [
            models.Index(fields=["event", "checked_in_at"]),
        ]

    def __str__(self) -> str:
        return str(self.ticket_id)
