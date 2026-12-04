from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.mixins import AuthorshipMixin
from core.common.models import BaseModel


class TicketType(AuthorshipMixin, BaseModel):
    """Inventory counters move with a row lock and an F() update, not a Python read-modify-write."""

    event = models.ForeignKey(
        "ticketing.Event",
        on_delete=models.PROTECT,
        related_name="ticket_types",
    )
    name = models.CharField(max_length=100)
    price_minor = models.BigIntegerField(
        validators=[MinValueValidator(1)],
        help_text=_("Price of one ticket in minor units. Free tickets are out of scope, so this is at least 1."),
    )
    total_quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    quantity_sold = models.PositiveIntegerField(default=0)
    quantity_reserved = models.PositiveIntegerField(default=0)
    sale_starts_at = models.DateTimeField()
    sale_ends_at = models.DateTimeField()
    max_per_purchase = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        verbose_name = _("Ticket type")
        verbose_name_plural = _("Ticket types")
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "name"],
                name="ticketing_tickettype_event_name_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(price_minor__gte=1),
                name="ticketing_tickettype_price_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(total_quantity__gte=1),
                name="ticketing_tickettype_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity_sold__gte=0, quantity_reserved__gte=0),
                name="ticketing_tickettype_counts_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity_sold__lte=models.F("total_quantity") - models.F("quantity_reserved")),
                name="ticketing_tickettype_inventory_cap",
            ),
            models.CheckConstraint(
                condition=models.Q(max_per_purchase__gte=1)
                & models.Q(max_per_purchase__lte=models.F("total_quantity")),
                name="ticketing_tickettype_max_per_purchase",
            ),
            models.CheckConstraint(
                condition=models.Q(sale_ends_at__gt=models.F("sale_starts_at")),
                name="ticketing_tickettype_sale_window",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if self.sale_starts_at and self.sale_ends_at and self.sale_ends_at <= self.sale_starts_at:
            errors["sale_ends_at"] = _("Sale end must be after sale start.")
        if (
            self.max_per_purchase is not None
            and self.total_quantity is not None
            and self.max_per_purchase > self.total_quantity
        ):
            errors["max_per_purchase"] = _("Maximum per purchase cannot exceed the total quantity.")
        sold = self.quantity_sold or 0
        reserved = self.quantity_reserved or 0
        if self.total_quantity is not None and sold + reserved > self.total_quantity:
            errors["quantity_sold"] = _("Sold and reserved quantities cannot exceed the total.")
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return self.name
