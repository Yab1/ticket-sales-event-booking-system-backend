from uuid import UUID

from django.http import Http404

from core.ticketing.models import ScannerAccount
from core.users.models import User


def scanner_account_for_user(*, user: User) -> ScannerAccount:
    try:
        return ScannerAccount.objects.select_related("user", "organizer").get(user=user)
    except ScannerAccount.DoesNotExist as exc:
        raise Http404("Scanner account not found.") from exc


def scanner_account_for_organizer(*, scanner_account_id: UUID, organizer_user: User) -> ScannerAccount:
    try:
        return ScannerAccount.objects.select_related("user", "organizer").get(
            pk=scanner_account_id,
            organizer__user=organizer_user,
        )
    except ScannerAccount.DoesNotExist as exc:
        raise Http404("Scanner account not found.") from exc
