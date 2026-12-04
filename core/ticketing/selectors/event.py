from uuid import UUID

from django.http import Http404

from core.ticketing.models import Event
from core.users.models import User


def event_for_organizer(*, event_id: UUID, organizer_user: User) -> Event:
    try:
        return Event.objects.select_related("organizer").get(pk=event_id, organizer__user=organizer_user)
    except Event.DoesNotExist as exc:
        raise Http404("Event not found.") from exc
