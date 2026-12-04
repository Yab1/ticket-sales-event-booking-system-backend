from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.ticketing.models import Event, EventPosAssignment, EventScannerAssignment
from core.ticketing.selectors.event import event_for_organizer
from core.ticketing.selectors.pos_account import pos_account_for_organizer
from core.ticketing.selectors.scanner_account import scanner_account_for_organizer
from core.users.models import User


@transaction.atomic
def event_pos_assign(*, organizer_user: User, event_id: UUID, pos_account_id: UUID) -> EventPosAssignment:
    event = _assignable_event(event_id=event_id, organizer_user=organizer_user)
    account = pos_account_for_organizer(pos_account_id=pos_account_id, organizer_user=organizer_user)
    if account.organizer_id != event.organizer_id:
        raise ValidationError({"pos_account": "The POS account must belong to the event organizer."})
    row = EventPosAssignment(event=event, pos_account=account, created_by=organizer_user)
    return _save_assignment(row=row, field="pos_account")


@transaction.atomic
def event_scanner_assign(
    *,
    organizer_user: User,
    event_id: UUID,
    scanner_account_id: UUID,
) -> EventScannerAssignment:
    event = _assignable_event(event_id=event_id, organizer_user=organizer_user)
    account = scanner_account_for_organizer(scanner_account_id=scanner_account_id, organizer_user=organizer_user)
    if account.organizer_id != event.organizer_id:
        raise ValidationError({"scanner_account": "The scanner account must belong to the event organizer."})
    row = EventScannerAssignment(event=event, scanner_account=account, created_by=organizer_user)
    return _save_assignment(row=row, field="scanner_account")


def _assignable_event(*, event_id: UUID, organizer_user: User) -> Event:
    event = event_for_organizer(event_id=event_id, organizer_user=organizer_user)
    if event.status == Event.Status.CANCELLED:
        raise ValidationError({"status": "A cancelled event cannot be changed."})
    return event


def _save_assignment(*, row, field: str):
    row.full_clean()
    try:
        row.save()
    except IntegrityError as exc:
        raise ValidationError({field: "This account is already assigned to the event."}) from exc
    return row
