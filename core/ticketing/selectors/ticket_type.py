from uuid import UUID

from django.http import Http404

from core.ticketing.models import TicketType
from core.users.models import User


def ticket_type_for_organizer(*, ticket_type_id: UUID, organizer_user: User) -> TicketType:
    try:
        return TicketType.objects.select_related("event", "event__organizer").get(
            pk=ticket_type_id,
            event__organizer__user=organizer_user,
        )
    except TicketType.DoesNotExist as exc:
        raise Http404("Ticket type not found.") from exc
