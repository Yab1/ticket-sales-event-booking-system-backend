from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.http import Http404
from django.utils import timezone

from core.ticketing.models import Booking, BookingItem, Event, Payment, Ticket
from core.ticketing.services import (
    assign_product_role,
    event_cancel,
    event_create,
    event_publish,
    event_update,
    organizer_approve,
    organizer_register,
    ticket_type_create,
    ticket_type_update,
)
from core.users.models import User

PASSWORD = "NotAWeakPassw0rd!"


def _organizer(*, username: str, email: str, phone: int, name: str):
    profile = organizer_register(username=username, email=email, password=PASSWORD, name=name, phone_number=phone)
    admin = User.objects.create_user(
        f"{username}_admin",
        f"{username}_admin@example.com",
        password=PASSWORD,
        phone_number=phone + 1,
    )
    assign_product_role(user=admin, role_code="administrator", assigned_by=None)
    return organizer_approve(organizer_id=profile.id, reviewed_by=admin)


def _window():
    starts = timezone.now() + timedelta(days=10)
    return starts, starts + timedelta(hours=3)


def _event(owner):
    starts, ends = _window()
    return event_create(
        organizer_user=owner.user,
        title="City Concert",
        description="Live band",
        category=Event.Category.CONCERT,
        venue="Main Hall",
        starts_at=starts,
        ends_at=ends,
    )


def _ticket_type(owner, event, *, price=50_000, total=10, maximum=4):
    starts, ends = _window()
    return ticket_type_create(
        event_id=event.id,
        organizer_user=owner.user,
        name="Regular",
        price_minor=price,
        total_quantity=total,
        sale_starts_at=timezone.now() - timedelta(days=1),
        sale_ends_at=ends,
        max_per_purchase=maximum,
    )


@pytest.mark.django_db
class EventServiceTests:
    def test_pending_organizer_cannot_create_an_event(self):
        profile = organizer_register(
            username="ev_wait",
            email="ev_wait@example.com",
            password=PASSWORD,
            name="Waiting",
            phone_number=251911130001,
        )
        starts, ends = _window()
        with pytest.raises(ValidationError):
            event_create(
                organizer_user=profile.user,
                title="Nope",
                description="Details",
                category=Event.Category.OTHER,
                venue="Hall",
                starts_at=starts,
                ends_at=ends,
            )

    def test_create_starts_as_draft_and_other_organizer_cannot_see_it(self):
        owner = _organizer(username="ev_own", email="ev_own@example.com", phone=251911130010, name="Owner")
        other = _organizer(username="ev_oth", email="ev_oth@example.com", phone=251911130020, name="Other")
        event = _event(owner)
        assert event.status == Event.Status.DRAFT
        assert event.organizer_id == owner.id
        assert event.reference_id
        starts, ends = _window()
        with pytest.raises(Http404):
            event_update(
                event_id=event.id,
                organizer_user=other.user,
                data={"title": "Stolen", "starts_at": starts, "ends_at": ends},
            )

    def test_end_must_be_after_start(self):
        owner = _organizer(username="ev_time", email="ev_time@example.com", phone=251911130030, name="Time")
        starts, _ends = _window()
        with pytest.raises(ValidationError):
            event_create(
                organizer_user=owner.user,
                title="Backwards",
                description="Details",
                category=Event.Category.WORKSHOP,
                venue="Room",
                starts_at=starts,
                ends_at=starts,
            )

    def test_publish_only_from_draft(self):
        owner = _organizer(username="ev_pub", email="ev_pub@example.com", phone=251911130040, name="Pub")
        event = _event(owner)
        published = event_publish(event_id=event.id, organizer_user=owner.user)
        assert published.status == Event.Status.PUBLISHED
        with pytest.raises(ValidationError):
            event_publish(event_id=event.id, organizer_user=owner.user)

    def test_ticket_type_rejects_a_free_or_oversized_purchase(self):
        owner = _organizer(username="ev_type", email="ev_type@example.com", phone=251911130050, name="Types")
        event = _event(owner)
        _starts, ends = _window()
        kwargs = {
            "event_id": event.id,
            "organizer_user": owner.user,
            "name": "VIP",
            "total_quantity": 5,
            "sale_starts_at": timezone.now() - timedelta(hours=1),
            "sale_ends_at": ends,
            "max_per_purchase": 2,
        }
        with pytest.raises(ValidationError):
            ticket_type_create(**kwargs, price_minor=0)
        oversized = {**kwargs, "price_minor": 50_000, "max_per_purchase": 9}
        with pytest.raises(ValidationError):
            ticket_type_create(**oversized)

    def test_cancel_releases_holds_and_voids_unused_tickets(self):
        owner = _organizer(username="ev_can", email="ev_can@example.com", phone=251911130060, name="Cancel")
        event = _event(owner)
        event_publish(event_id=event.id, organizer_user=owner.user)
        ticket_type = _ticket_type(owner, event)
        ticket_type.quantity_sold = 2
        ticket_type.quantity_reserved = 2
        ticket_type.save(update_fields=["quantity_sold", "quantity_reserved", "updated_at"])

        attendee = User.objects.create_user(
            "ev_fan",
            "ev_fan@example.com",
            password=PASSWORD,
            phone_number=251911130070,
        )
        confirmed = _booking(event, attendee, ticket_type, quantity=2, status=Booking.Status.CONFIRMED)
        pending = _booking(event, attendee, ticket_type, quantity=2, status=Booking.Status.PENDING)
        Payment.objects.create(
            booking=confirmed,
            amount_minor=confirmed.gross_minor,
            method=Payment.Method.SIMULATED,
            status=Payment.Status.SUCCEEDED,
            processed_at=timezone.now(),
        )
        pending_payment = Payment.objects.create(
            booking=pending,
            amount_minor=pending.gross_minor,
            method=Payment.Method.SIMULATED,
            status=Payment.Status.PENDING,
        )
        valid = Ticket.objects.create(
            booking=confirmed,
            booking_item=confirmed.items.get(),
            event=event,
            status=Ticket.Status.VALID,
            issued_at=timezone.now(),
        )
        used = Ticket.objects.create(
            booking=confirmed,
            booking_item=confirmed.items.get(),
            event=event,
            status=Ticket.Status.USED,
            issued_at=timezone.now(),
        )

        cancelled = event_cancel(event_id=event.id, organizer_user=owner.user)
        assert cancelled.status == Event.Status.CANCELLED
        ticket_type.refresh_from_db()
        pending.refresh_from_db()
        pending_payment.refresh_from_db()
        confirmed.refresh_from_db()
        valid.refresh_from_db()
        used.refresh_from_db()
        assert ticket_type.quantity_reserved == 0
        assert ticket_type.quantity_sold == 2
        assert pending.status == Booking.Status.CANCELLED
        assert pending_payment.status == Payment.Status.FAILED
        assert pending_payment.processed_at is not None
        assert confirmed.status == Booking.Status.CONFIRMED
        assert valid.status == Ticket.Status.VOID
        assert used.status == Ticket.Status.USED
        with pytest.raises(ValidationError):
            event_publish(event_id=event.id, organizer_user=owner.user)
        with pytest.raises(ValidationError):
            _ticket_type(owner, event)

    def test_price_change_does_not_rewrite_inventory(self):
        owner = _organizer(username="ev_price", email="ev_price@example.com", phone=251911130080, name="Price")
        event = _event(owner)
        ticket_type = _ticket_type(owner, event)
        ticket_type.quantity_sold = 2
        ticket_type.quantity_reserved = 1
        ticket_type.save(update_fields=["quantity_sold", "quantity_reserved", "updated_at"])

        updated = ticket_type_update(
            ticket_type_id=ticket_type.id,
            organizer_user=owner.user,
            data={"price_minor": 75_000, "quantity_sold": 99, "quantity_reserved": 99},
        )
        assert updated.price_minor == 75_000
        assert updated.quantity_sold == 2
        assert updated.quantity_reserved == 1
        with pytest.raises(ValidationError):
            ticket_type_update(
                ticket_type_id=ticket_type.id,
                organizer_user=owner.user,
                data={"total_quantity": 2},
            )


def _booking(event, attendee, ticket_type, *, quantity: int, status: str) -> Booking:
    gross = ticket_type.price_minor * quantity
    booking = Booking(
        event=event,
        attendee=attendee,
        channel=Booking.Channel.ONLINE,
        status=status,
        gross_minor=gross,
        platform_fee_minor=0,
        fee_rate_bps=0,
        expires_at=timezone.now() + timedelta(minutes=15),
        created_by=attendee,
        updated_by=attendee,
    )
    booking.full_clean()
    booking.save()
    item = BookingItem(
        booking=booking,
        ticket_type=ticket_type,
        quantity=quantity,
        unit_price_minor=ticket_type.price_minor,
        line_total_minor=gross,
    )
    item.full_clean()
    item.save()
    return booking
