from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.http import Http404
from django.utils import timezone

from core.common.exceptions import ConflictError
from core.ticketing.models import Booking, Event, FinancialTransaction, PayoutRequest, PlatformSettings
from core.ticketing.services import (
    assign_product_role,
    attendee_register,
    balance_for_organizer,
    booking_create,
    event_create,
    event_publish,
    organizer_approve,
    organizer_register,
    payment_create,
    payment_simulate,
    payout_account_create,
    payout_request_approve,
    payout_request_create,
    payout_request_reject,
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
    return organizer_approve(organizer_id=profile.id, reviewed_by=admin), admin


def _sale(owner):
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
    ticket_type = ticket_type_create(
        event_id=event.id,
        organizer_user=owner.user,
        name="Regular",
        price_minor=100_000,
        total_quantity=5,
        sale_starts_at=timezone.now() - timedelta(days=1),
        sale_ends_at=ends,
        max_per_purchase=1,
    )
    attendee = attendee_register(
        username="pay_fan",
        email="pay_fan@example.com",
        password=PASSWORD,
        phone_number=251911170030,
    )
    booking = booking_create(
        attendee=attendee,
        event_id=event.id,
        items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
    )
    payment = payment_create(attendee=attendee, booking_id=booking.id)
    payment_simulate(attendee=attendee, payment_id=payment.id, outcome="succeeded")
    return booking


def _account(owner, *, number: str = "100200300"):
    return payout_account_create(
        organizer_user=owner.user,
        holder_name="Ada Organizer",
        provider="Bank",
        account_number=number,
    )


@pytest.mark.django_db
class PayoutServiceTests:
    def test_request_reserves_balance_and_approval_posts_one_debit(self):
        owner, admin = _organizer(username="pay_own", email="pay_own@example.com", phone=251911170010, name="Owner")
        PlatformSettings.objects.create(fee_rate_bps=250)
        booking = _sale(owner)
        net = booking.gross_minor - booking.platform_fee_minor
        assert net == 97_500
        assert balance_for_organizer(organizer_user=owner.user) == {"ledger_minor": net, "available_minor": net}

        account = _account(owner)
        with pytest.raises(ValidationError):
            payout_request_create(organizer_user=owner.user, payout_account_id=account.id, amount_minor=net + 1)
        request = payout_request_create(organizer_user=owner.user, payout_account_id=account.id, amount_minor=40_000)
        assert request.status == PayoutRequest.Status.PENDING
        assert balance_for_organizer(organizer_user=owner.user)["available_minor"] == net - 40_000
        with pytest.raises(ConflictError) as pending:
            payout_request_create(organizer_user=owner.user, payout_account_id=account.id, amount_minor=1_000)
        assert pending.value.code == "payout_already_pending"

        rejected = payout_request_reject(payout_request_id=request.id, reviewed_by=admin, admin_note="Hold")
        assert rejected.status == PayoutRequest.Status.REJECTED
        assert FinancialTransaction.objects.filter(payout_request=rejected).count() == 0
        assert balance_for_organizer(organizer_user=owner.user) == {"ledger_minor": net, "available_minor": net}

        full = payout_request_create(organizer_user=owner.user, payout_account_id=account.id, amount_minor=net)
        approved = payout_request_approve(payout_request_id=full.id, reviewed_by=admin, admin_note="Paid")
        debit = FinancialTransaction.objects.get(payout_request=approved)
        assert approved.status == PayoutRequest.Status.APPROVED
        assert debit.kind == FinancialTransaction.Kind.PAYOUT
        assert debit.amount_minor == -net
        assert debit.payment_id is None
        assert balance_for_organizer(organizer_user=owner.user) == {"ledger_minor": 0, "available_minor": 0}
        with pytest.raises(ValidationError):
            payout_request_approve(payout_request_id=approved.id, reviewed_by=admin)

        confirmed_nets = 0
        for row in Booking.objects.filter(event__organizer=owner, status=Booking.Status.CONFIRMED):
            confirmed_nets += row.gross_minor - row.platform_fee_minor
        approved_total = (
            PayoutRequest.objects.filter(organizer=owner, status=PayoutRequest.Status.APPROVED).aggregate(
                total=Sum("amount_minor")
            )["total"]
            or 0
        )
        ledger = FinancialTransaction.objects.filter(organizer=owner).aggregate(total=Sum("amount_minor"))["total"]
        assert ledger == confirmed_nets - approved_total

    def test_inactive_and_foreign_accounts_cannot_be_used(self):
        owner, _admin = _organizer(username="pay_gate", email="pay_gate@example.com", phone=251911170110, name="Gate")
        other, _other_admin = _organizer(
            username="pay_oth",
            email="pay_oth@example.com",
            phone=251911170120,
            name="Other",
        )
        account = _account(owner)
        account.is_active = False
        account.save(update_fields=["is_active", "updated_at"])
        with pytest.raises(ValidationError):
            payout_request_create(organizer_user=owner.user, payout_account_id=account.id, amount_minor=1)
        foreign = _account(other, number="999")
        with pytest.raises(Http404):
            payout_request_create(organizer_user=owner.user, payout_account_id=foreign.id, amount_minor=1)

    def test_a_pending_organizer_cannot_open_a_payout_account(self):
        profile = organizer_register(
            username="pay_wait",
            email="pay_wait@example.com",
            password=PASSWORD,
            name="Waiting",
            phone_number=251911170210,
        )
        with pytest.raises(ValidationError):
            payout_account_create(
                organizer_user=profile.user,
                holder_name="Ada Organizer",
                provider="Bank",
                account_number="1",
            )
