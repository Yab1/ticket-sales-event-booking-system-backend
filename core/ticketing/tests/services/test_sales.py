from datetime import timedelta

import pytest
from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import Http404
from django.utils import timezone

from core.common.exceptions import ConflictError
from core.ticketing.models import (
    Booking,
    Event,
    EventPosAssignment,
    FinancialTransaction,
    Payment,
    PlatformSettings,
    Ticket,
)
from core.ticketing.services import (
    assign_product_role,
    attendee_register,
    booking_create,
    event_create,
    event_pos_assign,
    event_publish,
    event_scanner_assign,
    organizer_approve,
    organizer_register,
    payment_create,
    payment_simulate,
    pos_account_create,
    pos_account_set_active,
    pos_sale_create,
    scanner_account_create,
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


def _published(owner, *, title: str = "City Concert"):
    starts = timezone.now() + timedelta(days=10)
    ends = starts + timedelta(hours=3)
    event = event_create(
        organizer_user=owner.user,
        title=title,
        description="Live band",
        category=Event.Category.CONCERT,
        venue="Main Hall",
        starts_at=starts,
        ends_at=ends,
    )
    event_publish(event_id=event.id, organizer_user=owner.user)
    return event, ends


def _type(owner, event, ends, *, name: str = "Regular", price: int = 10_000, total: int = 10, maximum: int = 4):
    return ticket_type_create(
        event_id=event.id,
        organizer_user=owner.user,
        name=name,
        price_minor=price,
        total_quantity=total,
        sale_starts_at=timezone.now() - timedelta(days=1),
        sale_ends_at=ends,
        max_per_purchase=maximum,
    )


def _attendee(username: str, phone: int) -> User:
    return attendee_register(
        username=username,
        email=f"{username}@example.com",
        password=PASSWORD,
        phone_number=phone,
    )


@pytest.mark.django_db
class AssignmentTests:
    def test_accounts_assign_once_and_only_for_their_organizer(self):
        owner = _organizer(username="as_own", email="as_own@example.com", phone=251911150010, name="Owner")
        other = _organizer(username="as_oth", email="as_oth@example.com", phone=251911150020, name="Other")
        event, _ends = _published(owner)
        pos = pos_account_create(
            organizer_user=owner.user,
            username="as_pos",
            email="as_pos@example.com",
            password=PASSWORD,
            phone_number=251911150030,
        )
        scanner = scanner_account_create(
            organizer_user=owner.user,
            username="as_scan",
            email="as_scan@example.com",
            password=PASSWORD,
            phone_number=251911150040,
        )
        event_pos_assign(organizer_user=owner.user, event_id=event.id, pos_account_id=pos.id)
        event_scanner_assign(organizer_user=owner.user, event_id=event.id, scanner_account_id=scanner.id)
        with pytest.raises(ValidationError):
            event_pos_assign(organizer_user=owner.user, event_id=event.id, pos_account_id=pos.id)
        foreign = pos_account_create(
            organizer_user=other.user,
            username="as_pos2",
            email="as_pos2@example.com",
            password=PASSWORD,
            phone_number=251911150050,
        )
        with pytest.raises(Http404):
            event_pos_assign(organizer_user=owner.user, event_id=event.id, pos_account_id=foreign.id)


@pytest.mark.django_db
class OnlineSaleTests:
    def test_booking_uses_stored_prices_and_holds_stock(self):
        owner = _organizer(username="on_own", email="on_own@example.com", phone=251911150110, name="Owner")
        event, ends = _published(owner)
        regular = _type(owner, event, ends, name="Regular", price=10_000)
        vip = _type(owner, event, ends, name="VIP", price=50_000, total=5)
        PlatformSettings.objects.create(fee_rate_bps=250)
        attendee = _attendee("on_fan", 251911150130)
        booking = booking_create(
            attendee=attendee,
            event_id=event.id,
            items=[
                {"ticket_type_id": regular.id, "quantity": 2},
                {"ticket_type_id": vip.id, "quantity": 1},
            ],
        )
        assert booking.status == Booking.Status.PENDING
        assert booking.channel == Booking.Channel.ONLINE
        assert booking.gross_minor == 70_000
        assert booking.platform_fee_minor == 1_750
        assert booking.fee_rate_bps == 250
        assert sum(booking.items.values_list("line_total_minor", flat=True)) == booking.gross_minor
        regular.refresh_from_db()
        vip.refresh_from_db()
        assert regular.quantity_reserved == 2
        assert vip.quantity_reserved == 1
        remaining = booking.expires_at - timezone.now()
        limit = timedelta(minutes=settings.TICKETING_BOOKING_HOLD_MINUTES)
        assert timedelta(minutes=14) < remaining <= limit
        with pytest.raises(ValidationError):
            booking_create(
                attendee=attendee,
                event_id=event.id,
                items=[{"ticket_type_id": regular.id, "quantity": 1}, {"ticket_type_id": regular.id, "quantity": 1}],
            )

    def test_reserved_stock_blocks_the_next_buyer(self):
        owner = _organizer(username="on_cap", email="on_cap@example.com", phone=251911150140, name="Cap")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends, total=1, maximum=1)
        first = _attendee("on_first", 251911150150)
        second = _attendee("on_second", 251911150160)
        booking_create(attendee=first, event_id=event.id, items=[{"ticket_type_id": ticket_type.id, "quantity": 1}])
        with pytest.raises(ValidationError):
            booking_create(
                attendee=second,
                event_id=event.id,
                items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
            )

    def test_a_ticket_type_from_another_event_is_refused(self):
        owner = _organizer(username="on_mix", email="on_mix@example.com", phone=251911150170, name="Mix")
        event, ends = _published(owner)
        other, other_ends = _published(owner, title="Other Night")
        foreign = _type(owner, other, other_ends, name="Elsewhere")
        attendee = _attendee("on_mix_fan", 251911150180)
        with pytest.raises(ValidationError):
            booking_create(
                attendee=attendee,
                event_id=event.id,
                items=[{"ticket_type_id": foreign.id, "quantity": 1}],
            )

    def test_a_draft_event_is_not_on_sale(self):
        owner = _organizer(username="on_draft", email="on_draft@example.com", phone=251911150190, name="Draft")
        starts = timezone.now() + timedelta(days=3)
        ends = starts + timedelta(hours=2)
        event = event_create(
            organizer_user=owner.user,
            title="Draft",
            description="Not yet",
            category=Event.Category.OTHER,
            venue="Room",
            starts_at=starts,
            ends_at=ends,
        )
        ticket_type = _type(owner, event, ends, total=4, maximum=2)
        attendee = _attendee("on_draft_fan", 251911150200)
        with pytest.raises(ValidationError):
            booking_create(
                attendee=attendee,
                event_id=event.id,
                items=[{"ticket_type_id": ticket_type.id, "quantity": 3}],
            )

    def test_success_issues_tickets_once_and_posts_the_net(self):
        owner = _organizer(username="on_pay", email="on_pay@example.com", phone=251911150210, name="Pay")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends, price=10_000, total=5)
        PlatformSettings.objects.create(fee_rate_bps=250)
        attendee = _attendee("on_payer", 251911150220)
        other = _attendee("on_other", 251911150230)
        booking = booking_create(
            attendee=attendee,
            event_id=event.id,
            items=[{"ticket_type_id": ticket_type.id, "quantity": 2}],
        )
        payment = payment_create(attendee=attendee, booking_id=booking.id)
        assert payment.amount_minor == booking.gross_minor
        assert payment.method == Payment.Method.SIMULATED
        assert payment.status == Payment.Status.PENDING
        assert payment_create(attendee=attendee, booking_id=booking.id).id == payment.id
        with pytest.raises(Http404):
            payment_create(attendee=other, booking_id=booking.id)

        paid = payment_simulate(attendee=attendee, payment_id=payment.id, outcome=Payment.Status.SUCCEEDED)
        booking.refresh_from_db()
        ticket_type.refresh_from_db()
        tickets = list(Ticket.objects.filter(booking=booking))
        ledger = list(FinancialTransaction.objects.filter(payment=paid).order_by("kind"))
        assert paid.status == Payment.Status.SUCCEEDED
        assert paid.processed_at is not None
        assert booking.status == Booking.Status.CONFIRMED
        assert ticket_type.quantity_reserved == 0
        assert ticket_type.quantity_sold == 2
        assert len(tickets) == 2
        assert {ticket.event_id for ticket in tickets} == {event.id}
        assert all(ticket.qr_token and ticket.reference_id for ticket in tickets)
        assert all(ticket.qr_token != ticket.reference_id for ticket in tickets)
        assert sorted(row.amount_minor for row in ledger) == [-500, 20_000]
        assert sum(row.amount_minor for row in ledger) == booking.gross_minor - booking.platform_fee_minor

        again = payment_simulate(attendee=attendee, payment_id=payment.id, outcome=Payment.Status.FAILED)
        assert again.status == Payment.Status.SUCCEEDED
        assert Ticket.objects.filter(booking=booking).count() == 2
        assert FinancialTransaction.objects.filter(payment=paid).count() == 2

    def test_a_simulated_failure_returns_the_hold(self):
        owner = _organizer(username="on_fail", email="on_fail@example.com", phone=251911150240, name="Fail")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends, total=3, maximum=3)
        attendee = _attendee("on_fail_fan", 251911150250)
        booking = booking_create(
            attendee=attendee,
            event_id=event.id,
            items=[{"ticket_type_id": ticket_type.id, "quantity": 2}],
        )
        payment = payment_create(attendee=attendee, booking_id=booking.id)
        failed = payment_simulate(attendee=attendee, payment_id=payment.id, outcome=Payment.Status.FAILED)
        booking.refresh_from_db()
        ticket_type.refresh_from_db()
        assert failed.status == Payment.Status.FAILED
        assert booking.status == Booking.Status.FAILED
        assert ticket_type.quantity_reserved == 0
        assert Ticket.objects.filter(booking=booking).count() == 0
        assert FinancialTransaction.objects.filter(payment=failed).count() == 0

    def test_an_expired_hold_cannot_be_paid(self):
        owner = _organizer(username="on_exp", email="on_exp@example.com", phone=251911150260, name="Exp")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends, total=1, maximum=1)
        attendee = _attendee("on_exp_fan", 251911150270)
        booking = booking_create(
            attendee=attendee,
            event_id=event.id,
            items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
        )
        payment = payment_create(attendee=attendee, booking_id=booking.id)
        Booking.objects.filter(pk=booking.id).update(expires_at=timezone.now() - timedelta(minutes=1))
        with pytest.raises(ConflictError):
            payment_simulate(attendee=attendee, payment_id=payment.id, outcome=Payment.Status.SUCCEEDED)
        booking.refresh_from_db()
        payment.refresh_from_db()
        ticket_type.refresh_from_db()
        assert booking.status == Booking.Status.CANCELLED
        assert payment.status == Payment.Status.FAILED
        assert ticket_type.quantity_reserved == 0
        stored = payment_simulate(attendee=attendee, payment_id=payment.id, outcome=Payment.Status.SUCCEEDED)
        assert stored.status == Payment.Status.FAILED
        assert Ticket.objects.filter(booking=booking).count() == 0
        again = booking_create(
            attendee=attendee,
            event_id=event.id,
            items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
        )
        assert again.status == Booking.Status.PENDING

    def test_the_next_sale_releases_an_expired_hold(self):
        owner = _organizer(username="on_lazy", email="on_lazy@example.com", phone=251911150280, name="Lazy")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends, total=2, maximum=2)
        first = _attendee("on_lazy_a", 251911150290)
        second = _attendee("on_lazy_b", 251911150300)
        held = booking_create(
            attendee=first,
            event_id=event.id,
            items=[{"ticket_type_id": ticket_type.id, "quantity": 2}],
        )
        payment = payment_create(attendee=first, booking_id=held.id)
        Booking.objects.filter(pk=held.id).update(expires_at=timezone.now() - timedelta(minutes=1))
        booking_create(attendee=second, event_id=event.id, items=[{"ticket_type_id": ticket_type.id, "quantity": 2}])
        held.refresh_from_db()
        payment.refresh_from_db()
        ticket_type.refresh_from_db()
        assert held.status == Booking.Status.CANCELLED
        assert payment.status == Payment.Status.FAILED
        assert ticket_type.quantity_reserved == 2
        assert ticket_type.quantity_sold == 0

    def test_payment_is_refused_when_the_event_is_no_longer_published(self):
        owner = _organizer(username="on_gone", email="on_gone@example.com", phone=251911150310, name="Gone")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends, total=4)
        attendee = _attendee("on_gone_fan", 251911150320)
        booking = booking_create(
            attendee=attendee,
            event_id=event.id,
            items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
        )
        payment = payment_create(attendee=attendee, booking_id=booking.id)
        Event.objects.filter(pk=event.id).update(status=Event.Status.CANCELLED)
        with pytest.raises(ConflictError):
            payment_simulate(attendee=attendee, payment_id=payment.id, outcome=Payment.Status.SUCCEEDED)
        booking.refresh_from_db()
        payment.refresh_from_db()
        ticket_type.refresh_from_db()
        assert booking.status == Booking.Status.CANCELLED
        assert payment.status == Payment.Status.FAILED
        assert ticket_type.quantity_reserved == 0
        assert ticket_type.quantity_sold == 0
        assert Ticket.objects.filter(booking=booking).count() == 0

    def test_payment_amount_must_equal_the_booking_total(self):
        owner = _organizer(username="on_amt", email="on_amt@example.com", phone=251911150330, name="Amt")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends)
        attendee = _attendee("on_amt_fan", 251911150340)
        booking = booking_create(
            attendee=attendee,
            event_id=event.id,
            items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
        )
        payment = payment_create(attendee=attendee, booking_id=booking.id)
        payment.amount_minor = booking.gross_minor + 1
        payment.save(update_fields=["amount_minor", "updated_at"])
        with pytest.raises(ValidationError):
            payment_simulate(attendee=attendee, payment_id=payment.id, outcome=Payment.Status.SUCCEEDED)
        booking.refresh_from_db()
        ticket_type.refresh_from_db()
        assert booking.status == Booking.Status.PENDING
        assert ticket_type.quantity_reserved == 1
        assert Ticket.objects.filter(booking=booking).count() == 0


@pytest.mark.django_db
class PosSaleTests:
    def test_cash_sale_sells_stock_and_posts_the_gross_when_there_is_no_fee(self):
        owner = _organizer(username="ps_own", email="ps_own@example.com", phone=251911150410, name="Desk")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends, price=25_000, total=8)
        pos = pos_account_create(
            organizer_user=owner.user,
            username="ps_pos",
            email="ps_pos@example.com",
            password=PASSWORD,
            phone_number=251911150420,
        )
        event_pos_assign(organizer_user=owner.user, event_id=event.id, pos_account_id=pos.id)
        booking = pos_sale_create(
            pos_user=pos.user,
            event_id=event.id,
            items=[{"ticket_type_id": ticket_type.id, "quantity": 2}],
            buyer_name="Walk Up",
            buyer_phone="0911000000",
        )
        ticket_type.refresh_from_db()
        payment = booking.payment
        assert booking.channel == Booking.Channel.POS
        assert booking.status == Booking.Status.CONFIRMED
        assert booking.buyer_name == "Walk Up"
        assert booking.expires_at is None
        assert booking.gross_minor == 50_000
        assert booking.platform_fee_minor == 0
        assert payment.method == Payment.Method.CASH
        assert payment.status == Payment.Status.SUCCEEDED
        assert payment.amount_minor == booking.gross_minor
        assert ticket_type.quantity_sold == 2
        assert ticket_type.quantity_reserved == 0
        assert Ticket.objects.filter(booking=booking).count() == 2
        ledger = list(FinancialTransaction.objects.filter(payment=payment))
        assert [row.kind for row in ledger] == [FinancialTransaction.Kind.SALE_CREDIT]
        assert ledger[0].amount_minor == 50_000

    def test_a_pos_user_sells_only_assigned_events_while_active(self):
        owner = _organizer(username="ps_gate", email="ps_gate@example.com", phone=251911150430, name="Gate")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends)
        pos = pos_account_create(
            organizer_user=owner.user,
            username="ps_gate_pos",
            email="ps_gate_pos@example.com",
            password=PASSWORD,
            phone_number=251911150440,
        )
        with pytest.raises(Http404):
            pos_sale_create(
                pos_user=pos.user,
                event_id=event.id,
                items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
            )
        event_pos_assign(organizer_user=owner.user, event_id=event.id, pos_account_id=pos.id)
        pos_account_set_active(pos_account_id=pos.id, organizer_user=owner.user, is_active=False)
        with pytest.raises(ValidationError):
            pos_sale_create(
                pos_user=pos.user,
                event_id=event.id,
                items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
            )

    def test_a_pos_account_from_another_organizer_cannot_sell_this_event(self):
        owner = _organizer(username="ps_a", email="ps_a@example.com", phone=251911150450, name="A")
        other = _organizer(username="ps_b", email="ps_b@example.com", phone=251911150460, name="B")
        event, ends = _published(owner)
        ticket_type = _type(owner, event, ends)
        foreign = pos_account_create(
            organizer_user=other.user,
            username="ps_foreign",
            email="ps_foreign@example.com",
            password=PASSWORD,
            phone_number=251911150470,
        )
        EventPosAssignment.objects.create(event=event, pos_account=foreign, created_by=other.user)
        with pytest.raises(ValidationError):
            pos_sale_create(
                pos_user=foreign.user,
                event_id=event.id,
                items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
            )
        ticket_type.refresh_from_db()
        assert ticket_type.quantity_sold == 0
