from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.mixins import AuthorshipMixin, ReferenceIdMixin
from core.common.models import BaseModel


def local_cover_storage():
    """Event covers stay on local disk, even when the project default storage is object storage."""
    return FileSystemStorage()


class Event(ReferenceIdMixin, AuthorshipMixin, BaseModel):
    class Category(models.TextChoices):
        CONCERT = "concert", _("Concert")
        CONFERENCE = "conference", _("Conference")
        WORKSHOP = "workshop", _("Workshop")
        SPORTS = "sports", _("Sports")
        OTHER = "other", _("Other")

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PUBLISHED = "published", _("Published")
        CANCELLED = "cancelled", _("Cancelled")

    reference_id_prefix = "EVT"

    organizer = models.ForeignKey(
        "ticketing.Organizer",
        on_delete=models.PROTECT,
        related_name="events",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=32, choices=Category.choices)
    venue = models.CharField(max_length=255)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    cover_image = models.ImageField(
        upload_to="events/covers/%Y/%m/",
        storage=local_cover_storage,
        blank=True,
        max_length=512,
        help_text=_("Optional cover image, stored as a file under local media."),
    )

    class Meta:
        verbose_name = _("Event")
        verbose_name_plural = _("Events")
        ordering = ["-starts_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["draft", "published", "cancelled"]),
                name="ticketing_event_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(category__in=["concert", "conference", "workshop", "sports", "other"]),
                name="ticketing_event_category_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="ticketing_event_ends_after_start",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "starts_at"]),
            models.Index(fields=["category"]),
        ]

    def clean(self):
        super().clean()
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": _("End must be after start.")})

    def __str__(self) -> str:
        return self.title
