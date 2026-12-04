from uuid import UUID

from django.http import Http404

from core.ticketing.models import Booking, Payment
from core.users.models import User


def booking_for_attendee(*, booking_id: UUID, attendee: User) -> Booking:
    try:
        return Booking.objects.get(pk=booking_id, attendee=attendee)
    except Booking.DoesNotExist as exc:
        raise Http404("Booking not found.") from exc


def payment_for_attendee(*, payment_id: UUID, attendee: User) -> Payment:
    try:
        return Payment.objects.get(pk=payment_id, booking__attendee=attendee)
    except Payment.DoesNotExist as exc:
        raise Http404("Payment not found.") from exc
