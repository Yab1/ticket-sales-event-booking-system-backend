from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.mixins import AuthorshipMixin
from core.common.models import BaseModel


class PayoutAccount(AuthorshipMixin, BaseModel):
    organizer = models.ForeignKey(
        "ticketing.Organizer",
        on_delete=models.PROTECT,
        related_name="payout_accounts",
    )
    holder_name = models.CharField(max_length=255)
    provider = models.CharField(max_length=255)
    account_number = models.CharField(max_length=64)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Payout account")
        verbose_name_plural = _("Payout accounts")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.provider} {self.account_number}"
