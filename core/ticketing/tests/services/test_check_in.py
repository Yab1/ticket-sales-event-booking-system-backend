import threading
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection
from django.http import Http404
from django.utils import timezone

from core.common.exceptions import ConflictError
from core.ticketing.models import Booking, Event, EventScannerAssignment, Ticket, TicketCheckIn
from core.ticketing.services import (
    assign_product_role,
    attendee_register,
    booking_create,
    event_cancel,
    event_create,
    event_publish,
    event_scanner_assign,
    organizer_approve,
    organizer_register,
    payment_create,
    payment_simulate,
    scanner_account_create,
    scanner_account_set_active,
    ticket_check_in,
    ticket_type_create,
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


def _published(owner):
    starts = timezone.now() + timedelta(days=10)
    ends = starts + timedelta(hours=3)
    event = event_create(
        organizer_user=owner.user,
        title="City Concert",
        description="Live band",
        category=Event.Category.CONCERT,
        venue="Main Hall",
        starts_at=starts,
        ends_at=ends,
    )
    event_publish(event_id=event.id, organizer_user=owner.user)
    return event, ends


def _issued(owner, *, quantity: int = 1, phone: int):
    event, ends = _published(owner)
    ticket_type = ticket_type_create(
        event_id=event.id,
        organizer_user=owner.user,
        name="Regular",
        price_minor=10_000,
        total_quantity=10,
        sale_starts_at=timezone.now() - timedelta(days=1),
        sale_ends_at=ends,
        max_per_purchase=4,
    )
    attendee = attendee_register(
        username=f"ck_fan_{phone}",
        email=f"ck_fan_{phone}@example.com",
        password=PASSWORD,
        phone_number=phone,
    )
    booking = booking_create(
        attendee=attendee,
        event_id=event.id,
        items=[{"ticket_type_id": ticket_type.id, "quantity": quantity}],
    )
    payment = payment_create(attendee=attendee, booking_id=booking.id)
    payment_simulate(attendee=attendee, payment_id=payment.id, outcome="succeeded")
    return event, list(Ticket.objects.filter(booking=booking).order_by("created_at"))


def _scanner(owner, event, *, username: str, phone: int):
    account = scanner_account_create(
        organizer_user=owner.user,
        username=username,
        email=f"{username}@example.com",
        password=PASSWORD,
        phone_number=phone,
    )
    event_scanner_assign(organizer_user=owner.user, event_id=event.id, scanner_account_id=account.id)
    return account


@pytest.mark.django_db
class CheckInTests:
    def test_qr_token_and_ticket_number_each_check_in_once(self):
        owner = _organizer(username="ck_own", email="ck_own@example.com", phone=251911160010, name="Gate")
        event, tickets = _issued(owner, quantity=2, phone=251911160020)
        scanner = _scanner(owner, event, username="ck_scan", phone=251911160030)
        first, second = tickets

        checked = ticket_check_in(scanner_user=scanner.user, code=f"  {first.qr_token}  ")
        first.refresh_from_db()
        assert checked.ticket_id == first.id
        assert checked.event_id == event.id
        assert checked.scanner_account_id == scanner.id
        assert checked.checked_in_at is not None
        assert first.status == Ticket.Status.USED
        with pytest.raises(ConflictError) as used:
            ticket_check_in(scanner_user=scanner.user, code=first.reference_id)
        assert used.value.code == "ticket_already_used"
        assert TicketCheckIn.objects.filter(ticket=first).count() == 1

        by_number = ticket_check_in(scanner_user=scanner.user, code=second.reference_id.lower())
        second.refresh_from_db()
        assert by_number.ticket_id == second.id
        assert second.status == Ticket.Status.USED

    def test_an_unassigned_or_inactive_scanner_cannot_check_in(self):
        owner = _organizer(username="ck_gate", email="ck_gate@example.com", phone=251911160110, name="Gate")
        other = _organizer(username="ck_other", email="ck_other@example.com", phone=251911160120, name="Other")
        event, tickets = _issued(owner, phone=251911160130)
        ticket = tickets[0]
        stranger = scanner_account_create(
            organizer_user=other.user,
            username="ck_stranger",
            email="ck_stranger@example.com",
            password=PASSWORD,
            phone_number=251911160140,
        )
        with pytest.raises(ValidationError):
            ticket_check_in(scanner_user=stranger.user, code=ticket.qr_token)
        scanner = _scanner(owner, event, username="ck_idle", phone=251911160150)
        scanner_account_set_active(scanner_account_id=scanner.id, organizer_user=owner.user, is_active=False)
        with pytest.raises(ValidationError):
            ticket_check_in(scanner_user=scanner.user, code=ticket.qr_token)
        attendee = attendee_register(
            username="ck_plain",
            email="ck_plain@example.com",
            password=PASSWORD,
            phone_number=251911160160,
        )
        with pytest.raises(Http404):
            ticket_check_in(scanner_user=attendee, code=ticket.qr_token)
        ticket.refresh_from_db()
        assert ticket.status == Ticket.Status.VALID
        assert TicketCheckIn.objects.filter(ticket=ticket).count() == 0

    def test_a_scanner_from_another_organizer_cannot_use_a_forced_assignment(self):
        owner = _organizer(username="ck_home", email="ck_home@example.com", phone=251911160210, name="Home")
        other = _organizer(username="ck_away", email="ck_away@example.com", phone=251911160220, name="Away")
        event, tickets = _issued(owner, phone=251911160230)
        foreign = scanner_account_create(
            organizer_user=other.user,
            username="ck_foreign",
            email="ck_foreign@example.com",
            password=PASSWORD,
            phone_number=251911160240,
        )
        EventScannerAssignment.objects.create(event=event, scanner_account=foreign, created_by=other.user)
        with pytest.raises(ValidationError):
            ticket_check_in(scanner_user=foreign.user, code=tickets[0].qr_token)
        tickets[0].refresh_from_db()
        assert tickets[0].status == Ticket.Status.VALID

    def test_void_unconfirmed_and_closed_tickets_stay_unchecked(self):
        owner = _organizer(username="ck_void", email="ck_void@example.com", phone=251911160310, name="Void")
        event, tickets = _issued(owner, quantity=3, phone=251911160320)
        scanner = _scanner(owner, event, username="ck_void_scan", phone=251911160330)
        voided, unconfirmed, closed = tickets
        event_cancel(event_id=event.id, organizer_user=owner.user)
        with pytest.raises(ValidationError):
            ticket_check_in(scanner_user=scanner.user, code=voided.qr_token)

        event, tickets = _issued(owner, quantity=2, phone=251911160340)
        scanner = _scanner(owner, event, username="ck_void_scan_2", phone=251911160350)
        unconfirmed, closed = tickets
        Booking.objects.filter(pk=unconfirmed.booking_id).update(status=Booking.Status.CANCELLED)
        with pytest.raises(ValidationError):
            ticket_check_in(scanner_user=scanner.user, code=unconfirmed.qr_token)
        Event.objects.filter(pk=event.id).update(status=Event.Status.CANCELLED)
        with pytest.raises(ValidationError):
            ticket_check_in(scanner_user=scanner.user, code=closed.qr_token)
        for ticket in (voided, unconfirmed, closed):
            ticket.refresh_from_db()
            assert ticket.status != Ticket.Status.USED
        assert TicketCheckIn.objects.count() == 0

    def test_unknown_code_is_rejected(self):
        owner = _organizer(username="ck_miss", email="ck_miss@example.com", phone=251911160410, name="Miss")
        event, _tickets = _issued(owner, phone=251911160420)
        scanner = _scanner(owner, event, username="ck_miss_scan", phone=251911160430)
        with pytest.raises(ValidationError):
            ticket_check_in(scanner_user=scanner.user, code="")
        with pytest.raises(ValidationError):
            ticket_check_in(scanner_user=scanner.user, code="not-a-ticket")


@pytest.mark.django_db(transaction=True)
def test_two_scanners_cannot_check_in_the_same_ticket():
    owner = _organizer(username="ck_race", email="ck_race@example.com", phone=251911160510, name="Race")
    event, tickets = _issued(owner, phone=251911160520)
    first = _scanner(owner, event, username="ck_race_a", phone=251911160530)
    second = _scanner(owner, event, username="ck_race_b", phone=251911160540)
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def attempt(user_id):
        close_old_connections()
        try:
            barrier.wait(timeout=5)
            ticket_check_in(scanner_user=User.objects.get(pk=user_id), code=tickets[0].qr_token)
            outcomes.append("ok")
        except ConflictError:
            outcomes.append("rejected")
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(scanner.id,)) for scanner in (first.user, second.user)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)

    assert [thread.is_alive() for thread in threads] == [False, False]
    assert sorted(outcomes) == ["ok", "rejected"]
    assert TicketCheckIn.objects.filter(ticket=tickets[0]).count() == 1
    tickets[0].refresh_from_db()
    assert tickets[0].status == Ticket.Status.USED
