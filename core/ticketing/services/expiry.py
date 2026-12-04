from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.ticketing.models import Booking, BookingItem, Payment, TicketType
from core.ticketing.services.cache import bust_ticketing_cache
from core.ticketing.services.holds import SaleRetryError, release_reserved


def expire_pending_bookings() -> int:
    """Cancel every unpaid booking whose hold has passed, and release its stock.

    Lock order matches a sale: payment, then booking, then ticket types by id.
    """
    for _ in range(3):
        try:
            count = _expire_once()
        except SaleRetryError:
            continue
        if count:
            bust_ticketing_cache()
        return count
    raise ValidationError({"booking": "Expired bookings changed while they were being released. Try again."})


@transaction.atomic
def _expire_once() -> int:
    now = timezone.now()
    expired_ids = _pending_expired_ids(now=now)
    if not expired_ids:
        return 0
    payment_ids = list(Payment.objects.filter(booking_id__in=expired_ids).order_by("id").values_list("id", flat=True))
    type_ids = sorted(
        set(BookingItem.objects.filter(booking_id__in=expired_ids).values_list("ticket_type_id", flat=True))
    )
    if payment_ids:
        list(Payment.objects.select_for_update().filter(id__in=payment_ids).order_by("id"))
    list(Booking.objects.select_for_update().filter(id__in=expired_ids).order_by("id"))
    if type_ids:
        list(TicketType.objects.select_for_update().filter(id__in=type_ids).order_by("id"))
    if _pending_expired_ids(now=now) != expired_ids:
        raise SaleRetryError
    release_reserved(booking_ids=expired_ids)
    Booking.objects.filter(id__in=expired_ids, status=Booking.Status.PENDING).update(
        status=Booking.Status.CANCELLED,
        updated_at=now,
    )
    if payment_ids:
        Payment.objects.filter(id__in=payment_ids, status=Payment.Status.PENDING).update(
            status=Payment.Status.FAILED,
            processed_at=now,
            updated_at=now,
        )
    return len(expired_ids)


def _pending_expired_ids(*, now) -> list:
    return list(
        Booking.objects.filter(
            status=Booking.Status.PENDING,
            expires_at__isnull=False,
            expires_at__lte=now,
        )
        .order_by("id")
        .values_list("id", flat=True)
    )
