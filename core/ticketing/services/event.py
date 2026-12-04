from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.common.services import model_update
from core.ticketing.models import Booking, Event, Organizer, Payment, Ticket, TicketType
from core.ticketing.selectors.event import event_for_organizer
from core.ticketing.selectors.organizer import organizer_for_user
from core.ticketing.services.holds import release_reserved
from core.users.models import User

_EVENT_FIELDS = [
    "title",
    "description",
    "category",
    "venue",
    "starts_at",
    "ends_at",
    "cover_image",
    "updated_by",
]


class _CancelRetryError(Exception):
    """The set of pending bookings changed before the locks were held."""


def event_create(
    *,
    organizer_user: User,
    title: str,
    description: str,
    category: str,
    venue: str,
    starts_at,
    ends_at,
    cover_image=None,
) -> Event:
    profile = _approved_organizer(organizer_user=organizer_user)
    event = Event(
        organizer=profile,
        title=title.strip(),
        description=description,
        category=category,
        venue=venue.strip(),
        starts_at=starts_at,
        ends_at=ends_at,
        status=Event.Status.DRAFT,
        created_by=organizer_user,
        updated_by=organizer_user,
    )
    if cover_image is not None:
        event.cover_image = cover_image
    event.full_clean()
    event.save()
    return event


@transaction.atomic
def event_update(*, event_id: UUID, organizer_user: User, data: dict[str, Any]) -> Event:
    event = _editable_event(event_id=event_id, organizer_user=organizer_user)
    if "title" in data and isinstance(data["title"], str):
        data["title"] = data["title"].strip()
    if "venue" in data and isinstance(data["venue"], str):
        data["venue"] = data["venue"].strip()
    event, _ = model_update(
        instance=event,
        fields=_EVENT_FIELDS,
        data={**data, "updated_by": organizer_user},
    )
    return event


@transaction.atomic
def event_publish(*, event_id: UUID, organizer_user: User) -> Event:
    event = _editable_event(event_id=event_id, organizer_user=organizer_user)
    if event.status != Event.Status.DRAFT:
        raise ValidationError({"status": "Only a draft event can be published."})
    event.status = Event.Status.PUBLISHED
    event.updated_by = organizer_user
    event.full_clean()
    event.save(update_fields=["status", "updated_by", "updated_at"])
    return event


def event_cancel(*, event_id: UUID, organizer_user: User) -> Event:
    """Cancel an event, release held stock, and void tickets that were not used.

    Confirmed sales stay in the ledger. Pending online bookings are cancelled and
    their reserved quantity is returned. Locks are taken as payment, then booking,
    then ticket type id. If a new pending booking appears during that sequence,
    the attempt rolls back and retries.
    """
    for _ in range(3):
        try:
            return _event_cancel_once(event_id=event_id, organizer_user=organizer_user)
        except _CancelRetryError:
            continue
    raise ValidationError({"status": "The event could not be cancelled because a sale was still being saved."})


@transaction.atomic
def _event_cancel_once(*, event_id: UUID, organizer_user: User) -> Event:
    event = event_for_organizer(event_id=event_id, organizer_user=organizer_user)
    event = Event.objects.select_for_update().get(pk=event.pk)
    if event.status == Event.Status.CANCELLED:
        raise ValidationError({"status": "This event is already cancelled."})

    ticket_type_ids = list(TicketType.objects.filter(event=event).order_by("id").values_list("id", flat=True))
    booking_ids = list(
        Booking.objects.filter(event=event, status=Booking.Status.PENDING).order_by("id").values_list("id", flat=True)
    )
    payment_ids = list(Payment.objects.filter(booking_id__in=booking_ids).order_by("id").values_list("id", flat=True))

    if payment_ids:
        list(Payment.objects.select_for_update().filter(id__in=payment_ids).order_by("id"))
    if booking_ids:
        list(Booking.objects.select_for_update().filter(id__in=booking_ids).order_by("id"))
    if ticket_type_ids:
        list(TicketType.objects.select_for_update().filter(id__in=ticket_type_ids).order_by("id"))

    current_ids = list(
        Booking.objects.filter(event=event, status=Booking.Status.PENDING).order_by("id").values_list("id", flat=True)
    )
    if current_ids != booking_ids:
        raise _CancelRetryError

    release_reserved(booking_ids=booking_ids)
    now = timezone.now()
    if booking_ids:
        Booking.objects.filter(id__in=booking_ids, status=Booking.Status.PENDING).update(
            status=Booking.Status.CANCELLED,
            updated_by=organizer_user,
            updated_at=now,
        )
    if payment_ids:
        Payment.objects.filter(id__in=payment_ids, status=Payment.Status.PENDING).update(
            status=Payment.Status.FAILED,
            processed_at=now,
            updated_at=now,
        )
    Ticket.objects.filter(event=event, status=Ticket.Status.VALID).update(status=Ticket.Status.VOID, updated_at=now)

    event.status = Event.Status.CANCELLED
    event.updated_by = organizer_user
    event.full_clean()
    event.save(update_fields=["status", "updated_by", "updated_at"])
    return event


def _approved_organizer(*, organizer_user: User) -> Organizer:
    profile = organizer_for_user(user=organizer_user)
    if profile.status != Organizer.Status.APPROVED:
        raise ValidationError({"organizer": "Only an approved organizer can manage events."})
    return profile


def _editable_event(*, event_id: UUID, organizer_user: User) -> Event:
    _approved_organizer(organizer_user=organizer_user)
    owned = event_for_organizer(event_id=event_id, organizer_user=organizer_user)
    event = Event.objects.select_for_update().get(pk=owned.pk)
    if event.status == Event.Status.CANCELLED:
        raise ValidationError({"status": "A cancelled event cannot be changed."})
    return event
