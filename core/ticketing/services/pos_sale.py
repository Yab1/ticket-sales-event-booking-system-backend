from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.utils import timezone

from core.ticketing.constants import platform_fee_minor
from core.ticketing.models import Booking, Event, EventPosAssignment, Payment, TicketType
from core.ticketing.selectors.pos_account import pos_account_for_user
from core.ticketing.services.booking import (
    current_fee_rate_bps,
    quantities_from_items,
    require_published_event,
    save_booking_items,
)
from core.ticketing.services.booking import priced_lines_for_sale as priced_lines
from core.ticketing.services.fulfillment import issue_tickets, payment_matches_booking, post_sale_ledger
from core.ticketing.services.holds import lock_ticket_types_for_sale, run_sale, sell
from core.users.models import User


def pos_sale_create(
    *,
    pos_user: User,
    event_id: UUID,
    items: list[dict],
    buyer_name: str = "",
    buyer_phone: str = "",
) -> Booking:
    """Record a cash sale. Stock moves straight to sold. There is no hold."""
    account = pos_account_for_user(user=pos_user)
    if not account.user.is_active:
        raise ValidationError({"pos_account": "This point-of-sale account is inactive."})
    if not EventPosAssignment.objects.filter(event_id=event_id, pos_account=account).exists():
        raise Http404("Event not found.")
    quantities = quantities_from_items(items)
    return run_sale(
        lambda: _pos_sale_once(
            pos_user=pos_user,
            pos_account_id=account.id,
            event_id=event_id,
            quantities=quantities,
            buyer_name=buyer_name.strip(),
            buyer_phone=buyer_phone.strip(),
        )
    )


@transaction.atomic
def _pos_sale_once(
    *,
    pos_user: User,
    pos_account_id: UUID,
    event_id: UUID,
    quantities: dict[UUID, int],
    buyer_name: str,
    buyer_phone: str,
) -> Booking:
    event = Event.objects.select_related("organizer").get(pk=event_id)
    assignment = (
        EventPosAssignment.objects.select_related("pos_account")
        .filter(event_id=event_id, pos_account_id=pos_account_id)
        .first()
    )
    if assignment is None:
        raise Http404("Event not found.")
    if assignment.pos_account.organizer_id != event.organizer_id:
        raise ValidationError({"pos_account": "The POS account must belong to the event organizer."})
    found = TicketType.objects.filter(id__in=quantities, event=event).count()
    if found != len(quantities):
        raise ValidationError({"ticket_type": "Each ticket type must belong to this event."})

    locked = lock_ticket_types_for_sale(ticket_type_ids=list(quantities))
    event.refresh_from_db()
    event.organizer.refresh_from_db()
    require_published_event(event)
    now = timezone.now()
    lines, gross = priced_lines(locked=locked, quantities=quantities, now=now)
    rate = current_fee_rate_bps()
    fee = platform_fee_minor(gross_minor=gross, fee_rate_bps=rate)
    booking = Booking(
        event=event,
        pos_account_id=pos_account_id,
        channel=Booking.Channel.POS,
        status=Booking.Status.CONFIRMED,
        buyer_name=buyer_name,
        buyer_phone=buyer_phone,
        gross_minor=gross,
        platform_fee_minor=fee,
        fee_rate_bps=rate,
        created_by=pos_user,
        updated_by=pos_user,
    )
    booking.full_clean()
    booking.save()
    save_booking_items(booking=booking, lines=lines)
    for ticket_type, quantity, _unit, _line_total in lines:
        sell(ticket_type_id=ticket_type.id, quantity=quantity)
    payment = Payment(
        booking=booking,
        amount_minor=gross,
        method=Payment.Method.CASH,
        status=Payment.Status.SUCCEEDED,
        processed_at=now,
    )
    payment.full_clean()
    payment.save()
    payment_matches_booking(booking=booking, payment=payment)
    issue_tickets(booking=booking, issued_at=now)
    post_sale_ledger(organizer_id=event.organizer_id, booking=booking, payment=payment)
    return booking
