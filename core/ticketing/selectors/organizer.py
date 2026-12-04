from django.http import Http404

from core.ticketing.models import Organizer
from core.users.models import User


def organizer_for_user(*, user: User) -> Organizer:
    try:
        return Organizer.objects.select_related("user").get(user=user)
    except Organizer.DoesNotExist as exc:
        raise Http404("Organizer not found.") from exc
