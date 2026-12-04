from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone

from core.common.exceptions import ConflictError
from core.ticketing.models import Booking, Event, Payment, TicketType
from core.ticketing.selectors.booking import booking_for_attendee, payment_for_attendee
from core.ticketing.services.cache import bust_ticketing_cache
from core.ticketing.services.fulfillment import (
    issue_tickets,
    lines_match_gross,
    payment_matches_booking,
    post_sale_ledger,
)
from core.ticketing.services.holds import release_reserved, sell_reserved
from core.users.models import User

_NOT_PAYABLE = "This booking can no longer be paid."


def payment_create(*, attendee: User, booking_id: UUID) -> Payment:
    """Start the one simulated payment for an online booking. A second call returns that payment."""
    booking_for_attendee(booking_id=booking_id, attendee=attendee)
    try:
        return _payment_create_once(attendee=attendee, booking_id=booking_id)
    except _BookingClosedError as exc:
        raise ConflictError(_NOT_PAYABLE, "booking_not_payable") from exc


def payment_simulate(*, attendee: User, payment_id: UUID, outcome: str) -> Payment:
    """Apply a simulated result once. A finished payment returns the stored result."""
    if outcome not in (Payment.Status.SUCCEEDED, Payment.Status.FAILED):
        raise ValidationError({"outcome": "Outcome must be succeeded or failed."})
    payment_for_attendee(payment_id=payment_id, attendee=attendee)
    payment, conflict = _payment_simulate_once(payment_id=payment_id, attendee=attendee, outcome=outcome)
    bust_ticketing_cache()
    if conflict:
        raise ConflictError(_NOT_PAYABLE, "booking_not_payable")
    return payment


class _BookingClosedError(Exception):
    """The hold is expired, cancelled, or the event is no longer on sale."""


@transaction.atomic
def _payment_create_once(*, attendee: User, booking_id: UUID) -> Payment:
    booking = Booking.objects.select_for_update().get(pk=booking_id, attendee=attendee)
    existing = Payment.objects.filter(booking=booking).first()
    if existing is not None:
        return existing
    if not _can_start_payment(booking):
        raise _BookingClosedError
    payment = Payment(
        booking=booking,
        amount_minor=booking.gross_minor,
        method=Payment.Method.SIMULATED,
        status=Payment.Status.PENDING,
    )
    try:
        with transaction.atomic():
            payment.full_clean()
            payment.save()
    except IntegrityError:
        return Payment.objects.get(booking=booking)
    payment_matches_booking(booking=booking, payment=payment)
    return payment


@transaction.atomic
def _payment_simulate_once(*, payment_id: UUID, attendee: User, outcome: str) -> tuple[Payment, bool]:
    try:
        payment = Payment.objects.select_for_update().get(pk=payment_id)
    except Payment.DoesNotExist as exc:
        raise Http404("Payment not found.") from exc
    if not Booking.objects.filter(pk=payment.booking_id, attendee=attendee).exists():
        raise Http404("Payment not found.")
    if payment.status != Payment.Status.PENDING:
        return payment, False

    booking = Booking.objects.select_for_update().get(pk=payment.booking_id)
    type_ids = sorted(booking.items.values_list("ticket_type_id", flat=True))
    list(TicketType.objects.select_for_update().filter(id__in=type_ids).order_by("id"))
    payment_matches_booking(booking=booking, payment=payment)
    lines_match_gross(booking=booking)

    now = timezone.now()
    event_status = Event.objects.values_list("status", flat=True).get(pk=booking.event_id)
    expired = booking.expires_at is not None and booking.expires_at <= now
    on_sale = event_status == Event.Status.PUBLISHED and booking.status == Booking.Status.PENDING and not expired
    if outcome == Payment.Status.FAILED and on_sale:
        _finish_failed(booking=booking, payment=payment, status=Booking.Status.FAILED, now=now, attendee=attendee)
        return payment, False
    if not on_sale:
        if booking.status == Booking.Status.PENDING:
            _finish_failed(
                booking=booking,
                payment=payment,
                status=Booking.Status.CANCELLED,
                now=now,
                attendee=attendee,
            )
        else:
            _fail_payment(payment=payment, now=now)
        return payment, True

    _confirm(booking=booking, payment=payment, now=now, attendee=attendee)
    return payment, False


def _can_start_payment(booking: Booking) -> bool:
    if booking.channel != Booking.Channel.ONLINE or booking.status != Booking.Status.PENDING:
        return False
    if booking.expires_at is None or booking.expires_at <= timezone.now():
        return False
    event_status = Event.objects.values_list("status", flat=True).get(pk=booking.event_id)
    return event_status == Event.Status.PUBLISHED


def _confirm(*, booking: Booking, payment: Payment, now, attendee: User) -> None:
    for item in booking.items.all():
        sell_reserved(ticket_type_id=item.ticket_type_id, quantity=item.quantity)
    booking.status = Booking.Status.CONFIRMED
    booking.updated_by = attendee
    booking.full_clean()
    booking.save(update_fields=["status", "updated_by", "updated_at"])
    payment.status = Payment.Status.SUCCEEDED
    payment.processed_at = now
    payment.full_clean()
    payment.save(update_fields=["status", "processed_at", "updated_at"])
    issue_tickets(booking=booking, issued_at=now)
    organizer_id = Event.objects.values_list("organizer_id", flat=True).get(pk=booking.event_id)
    post_sale_ledger(organizer_id=organizer_id, booking=booking, payment=payment)


def _finish_failed(*, booking: Booking, payment: Payment, status: str, now, attendee: User) -> None:
    release_reserved(booking_ids=[booking.id])
    booking.status = status
    booking.updated_by = attendee
    booking.full_clean()
    booking.save(update_fields=["status", "updated_by", "updated_at"])
    _fail_payment(payment=payment, now=now)


def _fail_payment(*, payment: Payment, now) -> None:
    payment.status = Payment.Status.FAILED
    payment.processed_at = now
    payment.full_clean()
    payment.save(update_fields=["status", "processed_at", "updated_at"])
