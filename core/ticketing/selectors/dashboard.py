from core.security.services import user_has_permission
from core.ticketing.models import (
    Booking,
    Event,
    Organizer,
    PayoutRequest,
    PosAccount,
    ScannerAccount,
    Ticket,
    TicketCheckIn,
)
from core.ticketing.selectors.balance import organizer_balance
from core.users.models import User


def dashboard_for_user(*, user: User) -> dict:
    if user_has_permission(user=user, action="ticketing:event:list_all"):
        return {
            "organizers_pending": Organizer.objects.filter(status=Organizer.Status.PENDING).count(),
            "events": Event.objects.count(),
            "bookings": Booking.objects.filter(status=Booking.Status.CONFIRMED).count(),
            "payouts_pending": PayoutRequest.objects.filter(status=PayoutRequest.Status.PENDING).count(),
        }
    profile = Organizer.objects.filter(user=user, status=Organizer.Status.APPROVED).first()
    if profile is not None:
        balance = organizer_balance(organizer_id=profile.id)
        return {
            "events": Event.objects.filter(organizer=profile).count(),
            "bookings": Booking.objects.filter(event__organizer=profile, status=Booking.Status.CONFIRMED).count(),
            "ledger_minor": balance["ledger_minor"],
            "available_minor": balance["available_minor"],
        }
    if PosAccount.objects.filter(user=user).exists():
        return {"sales": Booking.objects.filter(pos_account__user=user, channel=Booking.Channel.POS).count()}
    if ScannerAccount.objects.filter(user=user).exists():
        return {"check_ins": TicketCheckIn.objects.filter(scanner_account__user=user).count()}
    return {
        "bookings": Booking.objects.filter(attendee=user).count(),
        "tickets": Ticket.objects.filter(booking__attendee=user, status=Ticket.Status.VALID).count(),
    }
