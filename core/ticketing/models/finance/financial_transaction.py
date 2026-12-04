from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.models import BaseModel


class FinancialTransactionQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError(_("Financial transactions are append-only."))

    def delete(self):
        raise ValidationError(_("Financial transactions are append-only."))

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError(_("Financial transactions are append-only."))


class FinancialTransaction(BaseModel):
    """Append-only ledger row. Balance is the sum of amount_minor for the organizer.

    Available balance subtracts pending payout requests from that sum.
    """

    class Kind(models.TextChoices):
        SALE_CREDIT = "sale_credit", _("Sale credit")
        PLATFORM_FEE = "platform_fee", _("Platform fee")
        PAYOUT = "payout", _("Payout")

    organizer = models.ForeignKey(
        "ticketing.Organizer",
        on_delete=models.PROTECT,
        related_name="financial_transactions",
    )
    kind = models.CharField(max_length=32, choices=Kind.choices)
    amount_minor = models.BigIntegerField(
        help_text=_("Signed. Sale credit is positive. Platform fee and payout are negative."),
    )
    payment = models.ForeignKey(
        "ticketing.Payment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_transactions",
    )
    payout_request = models.ForeignKey(
        "ticketing.PayoutRequest",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_transactions",
    )

    objects = FinancialTransactionQuerySet.as_manager()

    class Meta:
        verbose_name = _("Financial transaction")
        verbose_name_plural = _("Financial transactions")
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        kind="sale_credit",
                        amount_minor__gt=0,
                        payment__isnull=False,
                        payout_request__isnull=True,
                    )
                    | models.Q(
                        kind="platform_fee",
                        amount_minor__lt=0,
                        payment__isnull=False,
                        payout_request__isnull=True,
                    )
                    | models.Q(
                        kind="payout",
                        amount_minor__lt=0,
                        payout_request__isnull=False,
                        payment__isnull=True,
                    )
                ),
                name="ticketing_fin_txn_kind_shape",
            ),
            models.UniqueConstraint(
                fields=["payment", "kind"],
                condition=models.Q(payment__isnull=False),
                name="ticketing_fin_txn_payment_kind",
            ),
            models.UniqueConstraint(
                fields=["payout_request"],
                condition=models.Q(payout_request__isnull=False),
                name="ticketing_fin_txn_one_payout",
            ),
        ]
        indexes = [
            models.Index(fields=["organizer", "created_at"]),
        ]

    def clean(self):
        super().clean()
        linked_to_payment = bool(self.payment_id) and not self.payout_request_id
        linked_to_payout = bool(self.payout_request_id) and not self.payment_id
        if self.kind == self.Kind.SALE_CREDIT and not (
            linked_to_payment and self.amount_minor and self.amount_minor > 0
        ):
            raise ValidationError(_("A sale credit is a positive amount linked only to a payment."))
        if self.kind == self.Kind.PLATFORM_FEE and not (
            linked_to_payment and self.amount_minor is not None and self.amount_minor < 0
        ):
            raise ValidationError(_("A platform fee is a negative amount linked only to a payment."))
        if self.kind == self.Kind.PAYOUT and not (
            linked_to_payout and self.amount_minor is not None and self.amount_minor < 0
        ):
            raise ValidationError(_("A payout is a negative amount linked only to a payout request."))

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(_("Financial transactions are append-only."))
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(_("Financial transactions are append-only."))

    def __str__(self) -> str:
        return f"{self.kind}:{self.amount_minor}"
