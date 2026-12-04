from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.mixins import ReferenceIdMixin
from core.common.models import BaseModel


class PayoutRequest(ReferenceIdMixin, BaseModel):
    """At most one pending request per organizer. Rejection writes no ledger row."""

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        APPROVED = "approved", _("Approved")
        REJECTED = "rejected", _("Rejected")

    reference_id_prefix = "POR"

    organizer = models.ForeignKey(
        "ticketing.Organizer",
        on_delete=models.PROTECT,
        related_name="payout_requests",
    )
    payout_account = models.ForeignKey(
        "ticketing.PayoutAccount",
        on_delete=models.PROTECT,
        related_name="payout_requests",
    )
    amount_minor = models.BigIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    admin_note = models.TextField(blank=True, default="")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payout_requests_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Payout request")
        verbose_name_plural = _("Payout requests")
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_minor__gte=1),
                name="ticketing_payoutrequest_amount_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "approved", "rejected"]),
                name="ticketing_payoutrequest_status_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status="pending", reviewed_at__isnull=True, reviewed_by__isnull=True)
                    | models.Q(status__in=["approved", "rejected"], reviewed_at__isnull=False)
                ),
                name="ticketing_payoutrequest_review_shape",
            ),
            models.UniqueConstraint(
                fields=["organizer"],
                condition=models.Q(status="pending"),
                name="ticketing_payoutrequest_one_pending",
            ),
        ]

    def clean(self):
        super().clean()
        if self.status == self.Status.PENDING and (self.reviewed_at is not None or self.reviewed_by_id is not None):
            raise ValidationError(_("A pending payout has no review yet."))
        if self.status in {self.Status.APPROVED, self.Status.REJECTED} and self.reviewed_at is None:
            raise ValidationError({"reviewed_at": _("A reviewed payout needs a review time.")})

    def __str__(self) -> str:
        return self.reference_id or str(self.id)
