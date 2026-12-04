"""Stock holds. A sale locks payment, then booking, then ticket types by id."""

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import F, Sum
from django.utils import timezone

from core.ticketing.models import Booking, BookingItem, Payment, TicketType


class SaleRetryError(Exception):
    """The expired-hold set changed while locks were being taken."""


def run_sale(operation):
    """Retry a sale when an expired hold appears or disappears mid-lock."""
    for _ in range(3):
        try:
            return operation()
        except SaleRetryError:
            continue
    raise ValidationError({"items": "Those tickets were updated by another sale. Try again."})


def lock_ticket_types_for_sale(*, ticket_type_ids: list[UUID]) -> list[TicketType]:
    """Drop expired holds, then return the requested types locked in id order.

    The caller is inside ``transaction.atomic``. Expired bookings may name extra
    ticket types; those rows are locked too, in the same id order, before any
    counter changes. Raises ``SaleRetryError`` when that expired set moves.
    """
    requested = sorted(set(ticket_type_ids))
    now = timezone.now()
    expired_ids = _expired_booking_ids(ticket_type_ids=requested, now=now)
    extra_type_ids = list(
        BookingItem.objects.filter(booking_id__in=expired_ids).values_list("ticket_type_id", flat=True)
    )
    lock_ids = sorted(set(requested) | set(extra_type_ids))
    payment_ids = sorted(Payment.objects.filter(booking_id__in=expired_ids).values_list("id", flat=True))

    if payment_ids:
        list(Payment.objects.select_for_update().filter(id__in=payment_ids).order_by("id"))
    if expired_ids:
        list(Booking.objects.select_for_update().filter(id__in=expired_ids).order_by("id"))
    locked_rows = list(TicketType.objects.select_for_update().filter(id__in=lock_ids).order_by("id"))

    current_ids = _expired_booking_ids(ticket_type_ids=requested, now=now)
    if current_ids != expired_ids:
        raise SaleRetryError

    release_reserved(booking_ids=expired_ids)
    if expired_ids:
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

    by_id = {row.id: row for row in locked_rows}
    if any(type_id not in by_id for type_id in requested):
        raise ValidationError({"ticket_type": "Each ticket type must belong to this event."})
    chosen = [by_id[type_id] for type_id in requested]
    for ticket_type in chosen:
        ticket_type.refresh_from_db()
    return chosen


def release_reserved(*, booking_ids: list) -> None:
    """Return reserved quantity for these bookings. Callers hold the ticket-type locks."""
    if not booking_ids:
        return
    held = BookingItem.objects.filter(booking_id__in=booking_ids).values("ticket_type_id").annotate(qty=Sum("quantity"))
    for row in held:
        TicketType.objects.filter(pk=row["ticket_type_id"]).update(
            quantity_reserved=F("quantity_reserved") - row["qty"],
        )


def reserve(*, ticket_type_id: UUID, quantity: int) -> None:
    TicketType.objects.filter(pk=ticket_type_id).update(
        quantity_reserved=F("quantity_reserved") + quantity,
    )


def sell_reserved(*, ticket_type_id: UUID, quantity: int) -> None:
    TicketType.objects.filter(pk=ticket_type_id).update(
        quantity_reserved=F("quantity_reserved") - quantity,
        quantity_sold=F("quantity_sold") + quantity,
    )


def sell(*, ticket_type_id: UUID, quantity: int) -> None:
    TicketType.objects.filter(pk=ticket_type_id).update(
        quantity_sold=F("quantity_sold") + quantity,
    )


def _expired_booking_ids(*, ticket_type_ids: list[UUID], now) -> list[UUID]:
    if not ticket_type_ids:
        return []
    found = Booking.objects.filter(
        status=Booking.Status.PENDING,
        expires_at__isnull=False,
        expires_at__lte=now,
        items__ticket_type_id__in=ticket_type_ids,
    ).values_list("id", flat=True)
    return sorted(set(found))
