"""Tickets and ledger rows written when a payment succeeds."""

from django.core.exceptions import ValidationError
from django.utils import timezone

from core.ticketing.models import Booking, BookingItem, FinancialTransaction, Payment, Ticket


def payment_matches_booking(*, booking: Booking, payment: Payment) -> None:
    errors = {}
    if payment.amount_minor != booking.gross_minor:
        errors["amount_minor"] = "Payment amount must equal the booking total."
    if booking.channel == Booking.Channel.ONLINE and payment.method != Payment.Method.SIMULATED:
        errors["method"] = "An online booking can only be paid with a simulated payment."
    if booking.channel == Booking.Channel.POS and payment.method != Payment.Method.CASH:
        errors["method"] = "A point-of-sale booking is paid in cash."
    if errors:
        raise ValidationError(errors)


def lines_match_gross(*, booking: Booking) -> None:
    total = 0
    for item in booking.items.all():
        if item.line_total_minor != item.unit_price_minor * item.quantity:
            raise ValidationError({"line_total_minor": "Line total must equal unit price times quantity."})
        if item.ticket_type.event_id != booking.event_id:
            raise ValidationError({"ticket_type": "Each ticket type must belong to this event."})
        total += item.line_total_minor
    if total != booking.gross_minor:
        raise ValidationError({"gross_minor": "Line totals must add up to the booking total."})


def issue_tickets(*, booking: Booking, issued_at=None) -> list[Ticket]:
    """One ticket per seat. ``event`` is copied from the ticket type's event."""
    issued_at = issued_at or timezone.now()
    tickets: list[Ticket] = []
    items = booking.items.select_related("ticket_type")
    for item in items:
        if item.ticket_type.event_id != booking.event_id:
            raise ValidationError({"ticket_type": "Each ticket type must belong to this event."})
        tickets.extend(_tickets_for_item(booking=booking, item=item, issued_at=issued_at))
    return tickets


def post_sale_ledger(*, organizer_id, booking: Booking, payment: Payment) -> None:
    """Credit the gross, then debit the fee. The ledger sum is the organizer's net."""
    credit = FinancialTransaction(
        organizer_id=organizer_id,
        kind=FinancialTransaction.Kind.SALE_CREDIT,
        amount_minor=booking.gross_minor,
        payment=payment,
    )
    credit.full_clean()
    credit.save()
    if booking.platform_fee_minor <= 0:
        return
    fee = FinancialTransaction(
        organizer_id=organizer_id,
        kind=FinancialTransaction.Kind.PLATFORM_FEE,
        amount_minor=-booking.platform_fee_minor,
        payment=payment,
    )
    fee.full_clean()
    fee.save()


def _tickets_for_item(*, booking: Booking, item: BookingItem, issued_at) -> list[Ticket]:
    tickets = []
    for _ in range(item.quantity):
        ticket = Ticket(
            booking=booking,
            booking_item=item,
            event_id=item.ticket_type.event_id,
            status=Ticket.Status.VALID,
            issued_at=issued_at,
        )
        ticket.full_clean()
        ticket.save()
        tickets.append(ticket)
    return tickets
