from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.utils import timezone

from core.ticketing.constants import platform_fee_minor
from core.ticketing.models import Booking, BookingItem, Event, Organizer, PlatformSettings, TicketType
from core.ticketing.services.holds import lock_ticket_types_for_sale, reserve, run_sale
from core.users.models import User


def booking_create(*, attendee: User, event_id: UUID, items: list[dict]) -> Booking:
    """Hold tickets for an online booking. The price is the stored ticket-type price."""
    quantities = _quantities(items)
    return run_sale(lambda: _booking_create_once(attendee=attendee, event_id=event_id, quantities=quantities))


@transaction.atomic
def _booking_create_once(*, attendee: User, event_id: UUID, quantities: dict[UUID, int]) -> Booking:
    event = _event(event_id)
    _types_belong_to_event(event=event, quantities=quantities)
    locked = lock_ticket_types_for_sale(ticket_type_ids=list(quantities))
    event.refresh_from_db()
    event.organizer.refresh_from_db()
    _require_on_sale(event)
    now = timezone.now()
    lines, gross = _priced_lines(locked=locked, quantities=quantities, now=now)
    rate = _fee_rate_bps()
    fee = platform_fee_minor(gross_minor=gross, fee_rate_bps=rate)
    booking = Booking(
        event=event,
        attendee=attendee,
        channel=Booking.Channel.ONLINE,
        status=Booking.Status.PENDING,
        gross_minor=gross,
        platform_fee_minor=fee,
        fee_rate_bps=rate,
        expires_at=now + timedelta(minutes=settings.TICKETING_BOOKING_HOLD_MINUTES),
        created_by=attendee,
        updated_by=attendee,
    )
    booking.full_clean()
    booking.save()
    _save_items(booking=booking, lines=lines)
    for ticket_type, quantity, _unit, _line_total in lines:
        reserve(ticket_type_id=ticket_type.id, quantity=quantity)
    return booking


def priced_lines_for_sale(*, locked: list[TicketType], quantities: dict[UUID, int], now) -> tuple[list, int]:
    return _priced_lines(locked=locked, quantities=quantities, now=now)


def quantities_from_items(items: list[dict]) -> dict[UUID, int]:
    return _quantities(items)


def require_published_event(event: Event) -> None:
    _require_on_sale(event)


def current_fee_rate_bps() -> int:
    return _fee_rate_bps()


def save_booking_items(*, booking: Booking, lines: list) -> None:
    _save_items(booking=booking, lines=lines)


def _event(event_id: UUID) -> Event:
    try:
        return Event.objects.select_related("organizer").get(pk=event_id)
    except Event.DoesNotExist as exc:
        raise Http404("Event not found.") from exc


def _require_on_sale(event: Event) -> None:
    approved = event.organizer.status == Organizer.Status.APPROVED
    if event.status != Event.Status.PUBLISHED or not approved:
        raise ValidationError({"status": "Tickets are sold only for a published event."})


def _types_belong_to_event(*, event: Event, quantities: dict[UUID, int]) -> None:
    found = TicketType.objects.filter(id__in=quantities, event=event).count()
    if found != len(quantities):
        raise ValidationError({"ticket_type": "Each ticket type must belong to this event."})


def _priced_lines(*, locked: list[TicketType], quantities: dict[UUID, int], now) -> tuple[list, int]:
    by_id = {row.id: row for row in locked}
    lines = []
    gross = 0
    for type_id in sorted(quantities):
        ticket_type = by_id[type_id]
        quantity = quantities[type_id]
        if quantity > ticket_type.max_per_purchase:
            raise ValidationError({"quantity": "Quantity exceeds the maximum for this ticket type."})
        if not (ticket_type.sale_starts_at <= now <= ticket_type.sale_ends_at):
            raise ValidationError({"sale_ends_at": "This ticket type is not on sale."})
        left = ticket_type.total_quantity - ticket_type.quantity_sold - ticket_type.quantity_reserved
        if quantity > left:
            raise ValidationError({"quantity": "Not enough tickets left."})
        line_total = ticket_type.price_minor * quantity
        gross += line_total
        lines.append((ticket_type, quantity, ticket_type.price_minor, line_total))
    if gross < 1:
        raise ValidationError({"gross_minor": "A booking total must be at least 1."})
    return lines, gross


def _save_items(*, booking: Booking, lines: list) -> None:
    for ticket_type, quantity, unit_price, line_total in lines:
        item = BookingItem(
            booking=booking,
            ticket_type=ticket_type,
            quantity=quantity,
            unit_price_minor=unit_price,
            line_total_minor=line_total,
        )
        item.full_clean()
        item.save()


def _fee_rate_bps() -> int:
    rate = PlatformSettings.objects.order_by("created_at").values_list("fee_rate_bps", flat=True).first()
    return 0 if rate is None else rate


def _quantities(items: list[dict]) -> dict[UUID, int]:
    if not items:
        raise ValidationError({"items": "Choose at least one ticket."})
    quantities: dict[UUID, int] = {}
    for item in items:
        try:
            type_id = item["ticket_type_id"]
            quantity = item["quantity"]
        except (KeyError, TypeError) as exc:
            raise ValidationError({"items": "Each item needs a ticket type and a quantity."}) from exc
        if type_id in quantities:
            raise ValidationError({"items": "Each ticket type can appear once."})
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
            raise ValidationError({"quantity": "Quantity must be at least 1."})
        quantities[type_id] = quantity
    return quantities
