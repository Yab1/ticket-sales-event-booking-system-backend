from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.models import BaseModel


class BookingItem(BaseModel):
    booking = models.ForeignKey(
        "ticketing.Booking",
        on_delete=models.PROTECT,
        related_name="items",
    )
    ticket_type = models.ForeignKey(
        "ticketing.TicketType",
        on_delete=models.PROTECT,
        related_name="booking_items",
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price_minor = models.BigIntegerField(validators=[MinValueValidator(1)])
    line_total_minor = models.BigIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        verbose_name = _("Booking item")
        verbose_name_plural = _("Booking items")
        constraints = [
            models.UniqueConstraint(
                fields=["booking", "ticket_type"],
                name="ticketing_bookingitem_booking_type_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1),
                name="ticketing_bookingitem_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price_minor__gte=1),
                name="ticketing_bookingitem_price_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(line_total_minor=models.F("unit_price_minor") * models.F("quantity")),
                name="ticketing_bookingitem_line_total",
            ),
        ]

    def clean(self):
        super().clean()
        if None not in (self.unit_price_minor, self.quantity, self.line_total_minor):
            if self.line_total_minor != self.unit_price_minor * self.quantity:
                raise ValidationError({"line_total_minor": _("Line total must equal unit price times quantity.")})

    def __str__(self) -> str:
        return f"{self.booking_id}:{self.ticket_type_id}"
