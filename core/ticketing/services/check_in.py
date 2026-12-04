from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.common.exceptions import ConflictError
from core.ticketing.models import Booking, Event, EventScannerAssignment, Ticket, TicketCheckIn
from core.ticketing.selectors.scanner_account import scanner_account_for_user
from core.users.models import User

_ALREADY_USED = "This ticket is already checked in."


def ticket_check_in(*, scanner_user: User, code: str) -> TicketCheckIn:
    """Check in one ticket by its QR token or its ticket number.

    The ticket row is locked first. The unique check-in row is the backstop when
    two scanners pass the status check together.
    """
    account = scanner_account_for_user(user=scanner_user)
    if not account.user.is_active:
        raise ValidationError({"scanner_account": "This scanner account is inactive."})
    token = code.strip()
    if not token:
        raise ValidationError({"code": "Enter a ticket code."})
    return _check_in_once(scanner_account_id=account.id, organizer_id=account.organizer_id, code=token)


@transaction.atomic
def _check_in_once(*, scanner_account_id, organizer_id, code: str) -> TicketCheckIn:
    ticket = _locked_ticket(code)
    if ticket is None:
        raise ValidationError({"code": "Ticket not found."})
    event_organizer_id, event_status = Event.objects.values_list("organizer_id", "status").get(pk=ticket.event_id)
    assigned = EventScannerAssignment.objects.filter(
        event_id=ticket.event_id,
        scanner_account_id=scanner_account_id,
    ).exists()
    if not assigned or organizer_id != event_organizer_id:
        raise ValidationError({"event": "This scanner is not assigned to the event."})
    if ticket.status == Ticket.Status.USED:
        raise ConflictError(_ALREADY_USED, "ticket_already_used")
    if ticket.status != Ticket.Status.VALID:
        raise ValidationError({"status": "This ticket is no longer valid."})
    booking_status = Booking.objects.values_list("status", flat=True).get(pk=ticket.booking_id)
    if booking_status != Booking.Status.CONFIRMED:
        raise ValidationError({"status": "This ticket is not confirmed."})
    if event_status != Event.Status.PUBLISHED:
        raise ValidationError({"status": "This event is not open for check-in."})

    now = timezone.now()
    ticket.status = Ticket.Status.USED
    ticket.save(update_fields=["status", "updated_at"])
    try:
        with transaction.atomic():
            check_in = TicketCheckIn(
                ticket=ticket,
                event_id=ticket.event_id,
                scanner_account_id=scanner_account_id,
                checked_in_at=now,
            )
            check_in.full_clean()
            check_in.save()
    except IntegrityError as exc:
        raise ConflictError(_ALREADY_USED, "ticket_already_used") from exc
    return check_in


def _locked_ticket(code: str) -> Ticket | None:
    locked = Ticket.objects.select_for_update(of=("self",))
    ticket = locked.filter(qr_token=code).first()
    if ticket is not None:
        return ticket
    return locked.filter(reference_id__iexact=code).first()
