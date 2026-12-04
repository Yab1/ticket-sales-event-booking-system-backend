from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from core.common.services import model_update
from core.ticketing.models import Event, TicketType
from core.ticketing.selectors.event import event_for_organizer
from core.ticketing.selectors.organizer import organizer_for_user
from core.ticketing.selectors.ticket_type import ticket_type_for_organizer
from core.users.models import User

_TICKET_TYPE_FIELDS = [
    "name",
    "price_minor",
    "total_quantity",
    "sale_starts_at",
    "sale_ends_at",
    "max_per_purchase",
    "updated_by",
]


@transaction.atomic
def ticket_type_create(
    *,
    event_id: UUID,
    organizer_user: User,
    name: str,
    price_minor: int,
    total_quantity: int,
    sale_starts_at,
    sale_ends_at,
    max_per_purchase: int,
) -> TicketType:
    event = _open_event(event_id=event_id, organizer_user=organizer_user)
    ticket_type = TicketType(
        event=event,
        name=name.strip(),
        price_minor=price_minor,
        total_quantity=total_quantity,
        sale_starts_at=sale_starts_at,
        sale_ends_at=sale_ends_at,
        max_per_purchase=max_per_purchase,
        created_by=organizer_user,
        updated_by=organizer_user,
    )
    ticket_type.full_clean()
    ticket_type.save()
    return ticket_type


@transaction.atomic
def ticket_type_update(*, ticket_type_id: UUID, organizer_user: User, data: dict[str, Any]) -> TicketType:
    owned = ticket_type_for_organizer(ticket_type_id=ticket_type_id, organizer_user=organizer_user)
    if owned.event.status == Event.Status.CANCELLED:
        raise ValidationError({"status": "A cancelled event cannot be changed."})
    ticket_type = TicketType.objects.select_for_update().get(pk=owned.pk)
    if "name" in data and isinstance(data["name"], str):
        data["name"] = data["name"].strip()
    ticket_type, _ = model_update(
        instance=ticket_type,
        fields=_TICKET_TYPE_FIELDS,
        data={**data, "updated_by": organizer_user},
    )
    return ticket_type


def _open_event(*, event_id: UUID, organizer_user: User) -> Event:
    profile = organizer_for_user(user=organizer_user)
    if profile.status != profile.Status.APPROVED:
        raise ValidationError({"organizer": "Only an approved organizer can manage events."})
    owned = event_for_organizer(event_id=event_id, organizer_user=organizer_user)
    event = Event.objects.select_for_update().get(pk=owned.pk)
    if event.status == Event.Status.CANCELLED:
        raise ValidationError({"status": "A cancelled event cannot be changed."})
    return event
