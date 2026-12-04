from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.models import BaseModel


class Payment(BaseModel):
    """One payment attempt per booking. A failed attempt is not retried; the attendee starts a new booking."""

    class Method(models.TextChoices):
        SIMULATED = "simulated", _("Simulated")
        CASH = "cash", _("Cash")

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        SUCCEEDED = "succeeded", _("Succeeded")
        FAILED = "failed", _("Failed")

    booking = models.OneToOneField(
        "ticketing.Booking",
        on_delete=models.PROTECT,
        related_name="payment",
    )
    amount_minor = models.BigIntegerField(validators=[MinValueValidator(1)])
    method = models.CharField(max_length=16, choices=Method.choices)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Payment")
        verbose_name_plural = _("Payments")
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_minor__gte=1),
                name="ticketing_payment_amount_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(method__in=["simulated", "cash"]),
                name="ticketing_payment_method_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "succeeded", "failed"]),
                name="ticketing_payment_status_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status="pending", processed_at__isnull=True)
                    | (models.Q(processed_at__isnull=False) & ~models.Q(status="pending"))
                ),
                name="ticketing_payment_processed_at",
            ),
            models.CheckConstraint(
                condition=~models.Q(method="cash") | models.Q(status="succeeded"),
                name="ticketing_payment_cash_succeeded",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        pending = self.status == self.Status.PENDING
        if pending and self.processed_at is not None:
            errors["processed_at"] = _("A pending payment has no processed time.")
        if not pending and self.processed_at is None:
            errors["processed_at"] = _("A finished payment needs a processed time.")
        if self.method == self.Method.CASH and self.status != self.Status.SUCCEEDED:
            errors["status"] = _("A cash payment is recorded as succeeded.")
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.booking_id}:{self.status}"
