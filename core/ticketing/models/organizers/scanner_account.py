from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.mixins import AuthorshipMixin
from core.common.models import BaseModel


class ScannerAccount(AuthorshipMixin, BaseModel):
    """Scanner login owned by one organizer. Login is gated by users_user.is_active."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="scanner_account",
    )
    organizer = models.ForeignKey(
        "ticketing.Organizer",
        on_delete=models.PROTECT,
        related_name="scanner_accounts",
    )

    class Meta:
        verbose_name = _("Scanner account")
        verbose_name_plural = _("Scanner accounts")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return str(self.user_id)
