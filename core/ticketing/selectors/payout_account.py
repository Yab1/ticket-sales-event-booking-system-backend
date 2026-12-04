from uuid import UUID

from django.http import Http404

from core.ticketing.models import PayoutAccount
from core.users.models import User


def payout_account_for_organizer(*, payout_account_id: UUID, organizer_user: User) -> PayoutAccount:
    try:
        return PayoutAccount.objects.get(pk=payout_account_id, organizer__user=organizer_user)
    except PayoutAccount.DoesNotExist as exc:
        raise Http404("Payout account not found.") from exc
