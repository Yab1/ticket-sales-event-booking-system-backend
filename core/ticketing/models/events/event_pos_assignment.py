from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.models import BaseModel


class EventPosAssignment(BaseModel):
    event = models.ForeignKey(
        "ticketing.Event",
        on_delete=models.PROTECT,
        related_name="pos_assignments",
    )
    pos_account = models.ForeignKey(
        "ticketing.PosAccount",
        on_delete=models.PROTECT,
        related_name="event_assignments",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pos_assignments_created",
    )

    class Meta:
        verbose_name = _("Event POS assignment")
        verbose_name_plural = _("Event POS assignments")
        constraints = [
            models.UniqueConstraint(
                fields=["event", "pos_account"],
                name="ticketing_eventpos_event_account_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.event_id}:{self.pos_account_id}"
