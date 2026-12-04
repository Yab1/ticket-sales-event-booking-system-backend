from uuid import UUID

from django.http import Http404

from core.ticketing.models import PosAccount
from core.users.models import User


def pos_account_for_user(*, user: User) -> PosAccount:
    try:
        return PosAccount.objects.select_related("user", "organizer").get(user=user)
    except PosAccount.DoesNotExist as exc:
        raise Http404("Point-of-sale account not found.") from exc


def pos_account_for_organizer(*, pos_account_id: UUID, organizer_user: User) -> PosAccount:
    try:
        return PosAccount.objects.select_related("user", "organizer").get(
            pk=pos_account_id,
            organizer__user=organizer_user,
        )
    except PosAccount.DoesNotExist as exc:
        raise Http404("Point-of-sale account not found.") from exc
