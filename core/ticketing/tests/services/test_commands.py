from datetime import timedelta

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from core.ticketing.demo import DEMO_ACCOUNTS, DEMO_ADMIN_EMAIL, DEMO_PASSWORD
from core.ticketing.models import Booking, Event, Payment, Ticket, TicketType
from core.ticketing.services import (
    assign_product_role,
    attendee_register,
    booking_create,
    event_create,
    event_publish,
    organizer_approve,
    organizer_register,
    payment_create,
    ticket_type_create,
)
from core.ticketing.services.demo import seed_demo
from core.ticketing.services.expiry import expire_pending_bookings
from core.users.models import User


def _owner(phone: int):
    profile = organizer_register(
        username=f"ex_{phone}",
        email=f"ex_{phone}@example.com",
        password=DEMO_PASSWORD,
        name="Expiry Hall",
        phone_number=phone,
    )
    admin = User.objects.create_user(
        f"ex_admin_{phone}",
        f"ex_admin_{phone}@example.com",
        password=DEMO_PASSWORD,
        phone_number=phone + 1,
    )
    assign_product_role(user=admin, role_code="administrator", assigned_by=None)
    return organizer_approve(organizer_id=profile.id, reviewed_by=admin)


@pytest.mark.django_db
def test_expire_pending_bookings_releases_the_hold_and_fails_the_payment():
    owner = _owner(251911190101)
    starts = timezone.now() + timedelta(days=10)
    ends = starts + timedelta(hours=2)
    event = event_create(
        organizer_user=owner.user,
        title="Expiry Concert",
        description="Hold release",
        category=Event.Category.CONCERT,
        venue="Hall",
        starts_at=starts,
        ends_at=ends,
    )
    event_publish(event_id=event.id, organizer_user=owner.user)
    ticket_type = ticket_type_create(
        event_id=event.id,
        organizer_user=owner.user,
        name="Regular",
        price_minor=10_000,
        total_quantity=5,
        sale_starts_at=timezone.now() - timedelta(hours=1),
        sale_ends_at=ends,
        max_per_purchase=2,
    )
    attendee = attendee_register(
        username="ex_buyer",
        email="ex_buyer@example.com",
        password=DEMO_PASSWORD,
        phone_number=251911190103,
    )
    booking = booking_create(
        attendee=attendee,
        event_id=event.id,
        items=[{"ticket_type_id": ticket_type.id, "quantity": 2}],
    )
    payment_create(attendee=attendee, booking_id=booking.id)
    booking.expires_at = timezone.now() - timedelta(minutes=1)
    booking.save(update_fields=["expires_at", "updated_at"])

    assert expire_pending_bookings() == 1
    assert expire_pending_bookings() == 0
    booking.refresh_from_db()
    ticket_type.refresh_from_db()
    payment = Payment.objects.get(booking=booking)
    assert booking.status == Booking.Status.CANCELLED
    assert payment.status == Payment.Status.FAILED
    assert ticket_type.quantity_reserved == 0
    assert Ticket.objects.filter(booking=booking).count() == 0


@pytest.mark.django_db
def test_seed_demo_is_idempotent_and_create_admin_rejects_a_duplicate_email():
    assert seed_demo() == "created"
    assert seed_demo() == "already"
    assert User.objects.filter(email__in=[email for _, _, email, _ in DEMO_ACCOUNTS]).count() == 5
    assert Event.objects.filter(title="Addis Jazz Night", status=Event.Status.PUBLISHED).count() == 1
    assert Event.objects.filter(status=Event.Status.PUBLISHED).count() == 10
    assert TicketType.objects.filter(event__title="Addis Jazz Night").count() >= 1
    assert Booking.objects.filter(status=Booking.Status.CONFIRMED).count() == 1

    with pytest.raises(CommandError):
        call_command(
            "create_admin",
            username="other_admin",
            email=DEMO_ADMIN_EMAIL,
            password=DEMO_PASSWORD,
            phone=251911190199,
        )
