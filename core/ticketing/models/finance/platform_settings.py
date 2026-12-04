from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.mixins import AuthorshipMixin
from core.common.models import BaseModel


class PlatformSettings(AuthorshipMixin, BaseModel):
    """Single row. The fee is a percentage in basis points. 250 is 2.50%."""

    singleton = models.BooleanField(default=True, editable=False)
    fee_rate_bps = models.PositiveIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(10_000)],
        help_text=_("Basis points taken from each booking gross. The fee is floor(gross * rate / 10000), once."),
    )

    class Meta:
        verbose_name = _("Platform settings")
        verbose_name_plural = _("Platform settings")
        constraints = [
            models.UniqueConstraint(
                fields=["singleton"],
                condition=models.Q(singleton=True),
                name="ticketing_platformsettings_singleton",
            ),
            models.CheckConstraint(
                condition=models.Q(singleton=True),
                name="ticketing_platformsettings_singleton_true",
            ),
            models.CheckConstraint(
                condition=models.Q(fee_rate_bps__gte=0, fee_rate_bps__lte=10000),
                name="ticketing_platformsettings_fee_rate",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.fee_rate_bps} bps"
