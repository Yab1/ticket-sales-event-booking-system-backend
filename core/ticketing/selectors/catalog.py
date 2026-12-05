from uuid import UUID

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.http import Http404

from core.security.services import user_has_permission
from core.ticketing.filters import BookingFilter, EventFilter, OrganizerFilter, PayoutRequestFilter, TicketFilter
from core.ticketing.models import (
    Booking,
    Event,
    EventScannerAssignment,
    Organizer,
    PayoutAccount,
    PayoutRequest,
    PosAccount,
    ScannerAccount,
    Ticket,
    TicketCheckIn,
    TicketType,
)
from core.users.models import User

_EVENT_KEYS = frozenset({"status", "category", "title", "order_by"})
_BOOKING_KEYS = frozenset({"status", "event_id", "order_by", "q"})
_TICKET_KEYS = frozenset({"status", "event_id"})
_ORGANIZER_KEYS = frozenset({"status"})
_PAYOUT_KEYS = frozenset({"status"})


def _kept(filters: dict | None, keys: frozenset[str]) -> dict:
    raw = dict(filters or {})
    return {key: value for key, value in raw.items() if key in keys and value not in (None, "")}


def visible_events(*, user: User | AnonymousUser):
    qs = Event.objects.select_related("organizer")
    if not getattr(user, "is_authenticated", False):
        return qs.filter(status=Event.Status.PUBLISHED)
    if user_has_permission(user=user, action="ticketing:event:list_all"):
        return qs
    return (qs.filter(organizer__user=user) | qs.filter(status=Event.Status.PUBLISHED)).distinct()


def event_get(*, event_id: UUID | str, user: User | AnonymousUser) -> Event:
    qs = visible_events(user=user)
    key = str(event_id).strip()
    try:
        return qs.get(pk=UUID(key))
    except (ValueError, ValidationError, Event.DoesNotExist):
        pass
    try:
        return qs.get(reference_id__iexact=key)
    except Event.DoesNotExist as exc:
        raise Http404("Event not found.") from exc


def event_list(*, filters: dict | None, user: User | AnonymousUser):
    return EventFilter(_kept(filters, _EVENT_KEYS), queryset=visible_events(user=user)).qs


def ticket_type_list(*, event_id: UUID, user: User | AnonymousUser):
    event_get(event_id=event_id, user=user)
    return TicketType.objects.filter(event_id=event_id).order_by("name")


def _bookings_for(user: User):
    qs = Booking.objects.select_related("event", "attendee", "pos_account").prefetch_related("items")
    if user_has_permission(user=user, action="ticketing:booking:list_all"):
        return qs
    visible = qs.filter(attendee=user) | qs.filter(event__organizer__user=user) | qs.filter(pos_account__user=user)
    return visible.distinct()


def booking_get(*, booking_id: UUID | str, user: User) -> Booking:
    qs = _bookings_for(user)
    key = str(booking_id).strip()
    try:
        return qs.get(pk=UUID(key))
    except (ValueError, ValidationError, Booking.DoesNotExist):
        pass
    try:
        return qs.get(reference_id__iexact=key)
    except Booking.DoesNotExist as exc:
        raise Http404("Booking not found.") from exc


def booking_list(*, filters: dict | None, user: User):
    raw = dict(filters or {})
    scope = str(raw.pop("scope", "") or "").strip().lower()
    qs = _bookings_for(user)
    if scope == "mine":
        qs = qs.filter(attendee=user)
    elif scope == "hosted":
        if user_has_permission(user=user, action="ticketing:booking:list_all"):
            qs = qs
        else:
            qs = qs.filter(event__organizer__user=user)
    return BookingFilter(_kept(raw, _BOOKING_KEYS), queryset=qs).qs


def pos_sale_list(*, filters: dict | None, user: User):
    qs = _bookings_for(user).filter(channel=Booking.Channel.POS)
    if not user_has_permission(user=user, action="ticketing:booking:list_all"):
        qs = qs.filter(pos_account__user=user)
    return BookingFilter(_kept(filters, _BOOKING_KEYS), queryset=qs).qs


def _tickets_for(user: User):
    qs = Ticket.objects.select_related("event", "booking")
    if user_has_permission(user=user, action="ticketing:event:list_all"):
        return qs
    visible = (
        qs.filter(booking__attendee=user)
        | qs.filter(event__organizer__user=user)
        | qs.filter(booking__pos_account__user=user)
    )
    return visible.distinct()


def ticket_list(*, filters: dict | None, user: User):
    return TicketFilter(_kept(filters, _TICKET_KEYS), queryset=_tickets_for(user)).qs


def check_in_list(*, user: User):
    qs = TicketCheckIn.objects.select_related("ticket", "event", "scanner_account")
    if user_has_permission(user=user, action="ticketing:event:list_all"):
        return qs
    assigned = EventScannerAssignment.objects.filter(scanner_account__user=user).values("event_id")
    visible = (
        qs.filter(scanner_account__user=user)
        | qs.filter(event__organizer__user=user)
        | qs.filter(event_id__in=assigned)
    )
    return visible.distinct()


def organizer_list(*, filters: dict | None):
    return OrganizerFilter(_kept(filters, _ORGANIZER_KEYS), queryset=Organizer.objects.select_related("user")).qs


def pos_account_list(*, user: User):
    qs = PosAccount.objects.select_related("user", "organizer")
    if user_has_permission(user=user, action="ticketing:event:list_all"):
        return qs
    return qs.filter(organizer__user=user)


def scanner_account_list(*, user: User):
    qs = ScannerAccount.objects.select_related("user", "organizer")
    if user_has_permission(user=user, action="ticketing:event:list_all"):
        return qs
    return qs.filter(organizer__user=user)


def payout_account_list(*, user: User):
    qs = PayoutAccount.objects.select_related("organizer")
    if user_has_permission(user=user, action="ticketing:event:list_all"):
        return qs
    return qs.filter(organizer__user=user)


def payout_request_list(*, filters: dict | None, user: User):
    qs = PayoutRequest.objects.select_related("organizer", "payout_account")
    if not user_has_permission(user=user, action="ticketing:payout:list_all"):
        qs = qs.filter(organizer__user=user)
    return PayoutRequestFilter(_kept(filters, _PAYOUT_KEYS), queryset=qs).qs
