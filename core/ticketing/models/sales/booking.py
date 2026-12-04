from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.mixins import AuthorshipMixin, ReferenceIdMixin
from core.common.models import BaseModel


class Booking(ReferenceIdMixin, AuthorshipMixin, BaseModel):
    """Quote for a purchase. gross and fee are the quote. The ledger is what was posted.

    Online rows set expires_at from TICKETING_BOOKING_HOLD_MINUTES. A sale that locks
    the ticket type first releases expired pending rows for that type.
    """

    class Channel(models.TextChoices):
        ONLINE = "online", _("Online")
        POS = "pos", _("Point of sale")

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        CONFIRMED = "confirmed", _("Confirmed")
        FAILED = "failed", _("Failed")
        CANCELLED = "cancelled", _("Cancelled")

    reference_id_prefix = "BKG"

    event = models.ForeignKey(
        "ticketing.Event",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    attendee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ticket_bookings",
    )
    pos_account = models.ForeignKey(
        "ticketing.PosAccount",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bookings",
    )
    channel = models.CharField(max_length=16, choices=Channel.choices)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    buyer_name = models.CharField(max_length=255, blank=True, default="")
    buyer_phone = models.CharField(max_length=32, blank=True, default="")
    gross_minor = models.BigIntegerField(validators=[MinValueValidator(1)])
    platform_fee_minor = models.BigIntegerField(validators=[MinValueValidator(0)])
    fee_rate_bps = models.PositiveIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(10_000)],
        help_text=_("Fee rate copied from platform settings when the booking was created."),
    )
    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Set for online bookings only. Pending stock is released once this time has passed."),
    )

    class Meta:
        verbose_name = _("Booking")
        verbose_name_plural = _("Bookings")
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(channel__in=["online", "pos"]),
                name="ticketing_booking_channel_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "confirmed", "failed", "cancelled"]),
                name="ticketing_booking_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(gross_minor__gte=1),
                name="ticketing_booking_gross_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(platform_fee_minor__gte=0)
                & models.Q(platform_fee_minor__lte=models.F("gross_minor")),
                name="ticketing_booking_fee_within_gross",
            ),
            models.CheckConstraint(
                condition=models.Q(fee_rate_bps__gte=0, fee_rate_bps__lte=10000),
                name="ticketing_booking_fee_rate",
            ),
            models.CheckConstraint(
                condition=models.Q(channel="online") | models.Q(status="confirmed"),
                name="ticketing_booking_pos_confirmed",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        channel="online",
                        attendee__isnull=False,
                        pos_account__isnull=True,
                        expires_at__isnull=False,
                    )
                    | models.Q(
                        channel="pos",
                        attendee__isnull=True,
                        pos_account__isnull=False,
                        expires_at__isnull=True,
                    )
                ),
                name="ticketing_booking_channel_parties",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "expires_at"]),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if (
            self.gross_minor is not None
            and self.platform_fee_minor is not None
            and self.platform_fee_minor > self.gross_minor
        ):
            errors["platform_fee_minor"] = _("Fee cannot exceed the gross.")
        if self.channel == self.Channel.POS and self.status != self.Status.CONFIRMED:
            errors["status"] = _("A POS booking is confirmed when it is created.")
        if self.channel == self.Channel.ONLINE:
            if self.attendee_id is None:
                errors["attendee"] = _("An online booking needs an attendee.")
            if self.pos_account_id is not None:
                errors["pos_account"] = _("An online booking cannot name a POS account.")
            if self.expires_at is None:
                errors["expires_at"] = _("An online booking needs an expiry.")
        elif self.channel == self.Channel.POS:
            if self.pos_account_id is None:
                errors["pos_account"] = _("A POS booking needs a POS account.")
            if self.attendee_id is not None:
                errors["attendee"] = _("A POS booking cannot name an attendee.")
            if self.expires_at is not None:
                errors["expires_at"] = _("A POS booking does not hold a reservation.")
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return self.reference_id or str(self.id)
