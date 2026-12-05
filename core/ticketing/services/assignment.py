from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404

from core.security.services import user_has_permission
from core.ticketing.models import Event, EventPosAssignment, EventScannerAssignment, PosAccount, ScannerAccount
from core.ticketing.selectors.event import event_for_organizer
from core.ticketing.selectors.pos_account import pos_account_for_organizer
from core.ticketing.selectors.scanner_account import scanner_account_for_organizer
from core.users.models import User


@transaction.atomic
def event_pos_assign(*, organizer_user: User, event_id: UUID, pos_account_id: UUID) -> EventPosAssignment:
    event = _assignable_event(event_id=event_id, actor=organizer_user)
    account = _pos_account(pos_account_id=pos_account_id, actor=organizer_user)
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
    event = _assignable_event(event_id=event_id, actor=organizer_user)
    account = _scanner_account(scanner_account_id=scanner_account_id, actor=organizer_user)
    if account.organizer_id != event.organizer_id:
        raise ValidationError({"scanner_account": "The scanner account must belong to the event organizer."})
    row = EventScannerAssignment(event=event, scanner_account=account, created_by=organizer_user)
    return _save_assignment(row=row, field="scanner_account")


def _assignable_event(*, event_id: UUID, actor: User) -> Event:
    if user_has_permission(user=actor, action="ticketing:event:list_all"):
        try:
            event = Event.objects.select_related("organizer").get(pk=event_id)
        except Event.DoesNotExist as exc:
            raise Http404("Event not found.") from exc
    else:
        event = event_for_organizer(event_id=event_id, organizer_user=actor)
    if event.status == Event.Status.CANCELLED:
        raise ValidationError({"status": "A cancelled event cannot be changed."})
    return event


def _pos_account(*, pos_account_id: UUID, actor: User) -> PosAccount:
    if user_has_permission(user=actor, action="ticketing:event:list_all"):
        try:
            return PosAccount.objects.select_related("organizer").get(pk=pos_account_id)
        except PosAccount.DoesNotExist as exc:
            raise Http404("Point-of-sale account not found.") from exc
    return pos_account_for_organizer(pos_account_id=pos_account_id, organizer_user=actor)


def _scanner_account(*, scanner_account_id: UUID, actor: User) -> ScannerAccount:
    if user_has_permission(user=actor, action="ticketing:event:list_all"):
        try:
            return ScannerAccount.objects.select_related("organizer").get(pk=scanner_account_id)
        except ScannerAccount.DoesNotExist as exc:
            raise Http404("Scanner account not found.") from exc
    return scanner_account_for_organizer(scanner_account_id=scanner_account_id, organizer_user=actor)


def _save_assignment(*, row, field: str):
    row.full_clean()
    try:
        row.save()
    except IntegrityError as exc:
        raise ValidationError({field: "This account is already assigned to the event."}) from exc
    return row
