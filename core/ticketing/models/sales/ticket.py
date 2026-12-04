import secrets

from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.mixins import ReferenceIdMixin
from core.common.models import BaseModel


def generate_qr_token() -> str:
    return secrets.token_urlsafe(32)


class Ticket(ReferenceIdMixin, BaseModel):
    """One admission. reference_id is the ticket number a scanner may type. qr_token is what the QR encodes."""

    class Status(models.TextChoices):
        VALID = "valid", _("Valid")
        USED = "used", _("Used")
        VOID = "void", _("Void")

    reference_id_prefix = "TKT"

    qr_token = models.CharField(max_length=64, unique=True, default=generate_qr_token)
    booking = models.ForeignKey(
        "ticketing.Booking",
        on_delete=models.PROTECT,
        related_name="tickets",
    )
    booking_item = models.ForeignKey(
        "ticketing.BookingItem",
        on_delete=models.PROTECT,
        related_name="tickets",
    )
    event = models.ForeignKey(
        "ticketing.Event",
        on_delete=models.PROTECT,
        related_name="tickets",
        help_text=_("Copied from the booking item's event for scan lookups."),
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.VALID,
    )
    issued_at = models.DateTimeField()

    class Meta:
        verbose_name = _("Ticket")
        verbose_name_plural = _("Tickets")
        ordering = ["-issued_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["valid", "used", "void"]),
                name="ticketing_ticket_status_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["event", "status"]),
        ]

    def __str__(self) -> str:
        return self.reference_id or str(self.id)
