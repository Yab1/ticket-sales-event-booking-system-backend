from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.mixins import AuthorshipMixin, ReferenceIdMixin
from core.common.models import BaseModel


class Organizer(ReferenceIdMixin, AuthorshipMixin, BaseModel):
    """Organizer profile. The organizer role is granted only when status becomes approved."""

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        APPROVED = "approved", _("Approved")
        REJECTED = "rejected", _("Rejected")

    reference_id_prefix = "ORG"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="organizer_profile",
    )
    name = models.CharField(max_length=255)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    rejection_note = models.TextField(blank=True, default="")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="organizers_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Organizer")
        verbose_name_plural = _("Organizers")
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "approved", "rejected"]),
                name="ticketing_organizer_status_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(status="rejected") | ~models.Q(rejection_note=""),
                name="ticketing_organizer_rejection_note",
            ),
        ]

    def clean(self):
        super().clean()
        if self.status == self.Status.REJECTED and not self.rejection_note.strip():
            raise ValidationError({"rejection_note": _("A rejected organizer needs a note.")})

    def __str__(self) -> str:
        return self.name
