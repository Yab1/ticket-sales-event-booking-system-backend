from datetime import timedelta

from django.utils import timezone

from core.ticketing.demo import (
    DEMO_ADMIN_EMAIL,
    DEMO_ATTENDEE_EMAIL,
    DEMO_ORGANIZER_EMAIL,
    DEMO_PASSWORD,
    DEMO_POS_EMAIL,
    DEMO_SCANNER_EMAIL,
)
from core.ticketing.models import Event, Payment
from core.ticketing.services.administrator import administrator_create
from core.ticketing.services.assignment import event_pos_assign, event_scanner_assign
from core.ticketing.services.attendee import attendee_register
from core.ticketing.services.booking import booking_create
from core.ticketing.services.event import event_create, event_publish
from core.ticketing.services.organizer import organizer_approve, organizer_register
from core.ticketing.services.payment import payment_create, payment_simulate
from core.ticketing.services.payout import payout_account_create
from core.ticketing.services.platform_settings import platform_settings_update
from core.ticketing.services.pos_account import pos_account_create
from core.ticketing.services.scanner_account import scanner_account_create
from core.ticketing.services.ticket_type import ticket_type_create
from core.users.models import User


def seed_demo() -> str:
    """Create the five demo roles, one published event, and one paid ticket.

    A second run leaves the existing rows alone.
    """
    if User.objects.filter(email=DEMO_ADMIN_EMAIL).exists():
        return "already"
    admin = administrator_create(
        username="demo_admin",
        email=DEMO_ADMIN_EMAIL,
        password=DEMO_PASSWORD,
        phone_number=251911190001,
    )
    profile = organizer_register(
        username="demo_organizer",
        email=DEMO_ORGANIZER_EMAIL,
        password=DEMO_PASSWORD,
        name="Demo Hall",
        phone_number=251911190002,
    )
    organizer_approve(organizer_id=profile.id, reviewed_by=admin)
    attendee = attendee_register(
        username="demo_attendee",
        email=DEMO_ATTENDEE_EMAIL,
        password=DEMO_PASSWORD,
        phone_number=251911190003,
    )
    platform_settings_update(fee_rate_bps=250, updated_by=admin)
    starts = timezone.now() + timedelta(days=30)
    ends = starts + timedelta(hours=3)
    event = event_create(
        organizer_user=profile.user,
        title="Addis Jazz Night",
        description="A sample published event for the demo accounts.",
        category=Event.Category.CONCERT,
        venue="Demo Hall",
        starts_at=starts,
        ends_at=ends,
    )
    ticket_type = ticket_type_create(
        event_id=event.id,
        organizer_user=profile.user,
        name="Regular",
        price_minor=50_000,
        total_quantity=20,
        sale_starts_at=timezone.now() - timedelta(days=1),
        sale_ends_at=ends,
        max_per_purchase=4,
    )
    event_publish(event_id=event.id, organizer_user=profile.user)
    pos = pos_account_create(
        organizer_user=profile.user,
        username="demo_pos",
        email=DEMO_POS_EMAIL,
        password=DEMO_PASSWORD,
        phone_number=251911190004,
    )
    scanner = scanner_account_create(
        organizer_user=profile.user,
        username="demo_scanner",
        email=DEMO_SCANNER_EMAIL,
        password=DEMO_PASSWORD,
        phone_number=251911190005,
    )
    event_pos_assign(organizer_user=profile.user, event_id=event.id, pos_account_id=pos.id)
    event_scanner_assign(organizer_user=profile.user, event_id=event.id, scanner_account_id=scanner.id)
    payout_account_create(
        organizer_user=profile.user,
        holder_name="Demo Hall",
        provider="Demo Bank",
        account_number="100200300",
    )
    booking = booking_create(
        attendee=attendee,
        event_id=event.id,
        items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
    )
    payment = payment_create(attendee=attendee, booking_id=booking.id)
    payment_simulate(attendee=attendee, payment_id=payment.id, outcome=Payment.Status.SUCCEEDED)
    return "created"
