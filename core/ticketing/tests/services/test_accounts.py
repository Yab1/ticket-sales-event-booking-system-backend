import pytest
from django.core.exceptions import ValidationError
from django.http import Http404

from core.security.models import UserRole
from core.ticketing.models import Organizer
from core.ticketing.services import (
    assign_product_role,
    attendee_register,
    organizer_approve,
    organizer_register,
    organizer_reject,
    organizer_update,
    pos_account_create,
    pos_account_set_active,
    scanner_account_create,
)
from core.ticketing.services.roles import PRODUCT_ROLE_CODES
from core.users.models import User

PASSWORD = "NotAWeakPassw0rd!"


def _user(*, username: str, email: str, phone: int) -> User:
    return User.objects.create_user(
        username,
        email,
        password=PASSWORD,
        phone_number=phone,
    )


def _admin() -> User:
    user = _user(username="platform_admin", email="admin@example.com", phone=251911110001)
    assign_product_role(user=user, role_code="administrator", assigned_by=None)
    return user


def _role_codes(user: User) -> set[str]:
    return set(
        UserRole.objects.filter(user=user, role__code__in=PRODUCT_ROLE_CODES).values_list("role__code", flat=True)
    )


@pytest.mark.django_db
class AccountServiceTests:
    def test_attendee_is_lowercased_and_gets_one_role(self):
        user = attendee_register(username="Ada", email="Ada@Example.com", password=PASSWORD, phone_number=251911110002)
        assert user.email == "ada@example.com"
        assert user.check_password(PASSWORD)
        assert user.must_change_password is False
        assert _role_codes(user) == {"attendee"}

    def test_duplicate_email_differs_only_by_case(self):
        attendee_register(username="ada_one", email="Ada@Example.com", password=PASSWORD, phone_number=251911110003)
        with pytest.raises(ValidationError):
            attendee_register(username="ada_two", email="ada@example.com", password=PASSWORD, phone_number=251911110004)

    def test_second_product_role_is_refused(self):
        user = attendee_register(username="ada_role", email="ada_role@example.com", password=PASSWORD)
        with pytest.raises(ValidationError):
            assign_product_role(user=user, role_code="organizer", assigned_by=None)

    def test_organizer_stays_pending_without_a_role(self):
        profile = organizer_register(
            username="org_pending",
            email="Org@Example.com",
            password=PASSWORD,
            name="  Hall Events  ",
            phone_number=251911110005,
        )
        assert profile.status == Organizer.Status.PENDING
        assert profile.name == "Hall Events"
        assert profile.user.email == "org@example.com"
        assert _role_codes(profile.user) == set()
        assert profile.reference_id

    def test_approval_grants_the_organizer_role_once(self):
        admin = _admin()
        profile = organizer_register(
            username="org_ok",
            email="org_ok@example.com",
            password=PASSWORD,
            name="Ok Events",
            phone_number=251911110006,
        )
        approved = organizer_approve(organizer_id=profile.id, reviewed_by=admin)
        assert approved.status == Organizer.Status.APPROVED
        assert approved.reviewed_by_id == admin.id
        assert approved.reviewed_at is not None
        assert _role_codes(approved.user) == {"organizer"}
        with pytest.raises(ValidationError):
            organizer_approve(organizer_id=profile.id, reviewed_by=admin)

    def test_rejection_keeps_the_role_unset(self):
        admin = _admin()
        profile = organizer_register(
            username="org_no",
            email="org_no@example.com",
            password=PASSWORD,
            name="No Events",
            phone_number=251911110007,
        )
        with pytest.raises(ValidationError):
            organizer_reject(organizer_id=profile.id, reviewed_by=admin, rejection_note="  ")
        rejected = organizer_reject(organizer_id=profile.id, reviewed_by=admin, rejection_note="Incomplete profile")
        assert rejected.status == Organizer.Status.REJECTED
        assert _role_codes(rejected.user) == set()
        with pytest.raises(ValidationError):
            organizer_approve(organizer_id=profile.id, reviewed_by=admin)

    def test_pending_organizer_cannot_create_a_pos_account(self):
        profile = organizer_register(
            username="org_wait",
            email="org_wait@example.com",
            password=PASSWORD,
            name="Waiting",
            phone_number=251911110008,
        )
        with pytest.raises(ValidationError):
            pos_account_create(
                organizer_user=profile.user,
                username="door_wait",
                email="door_wait@example.com",
                password=PASSWORD,
            )

    def test_approved_organizer_creates_and_deactivates_a_pos_account(self):
        admin = _admin()
        owner = organizer_register(
            username="org_pos",
            email="org_pos@example.com",
            password=PASSWORD,
            name="Door Sales",
            phone_number=251911110009,
        )
        other = organizer_register(
            username="org_other",
            email="org_other@example.com",
            password=PASSWORD,
            name="Other Hall",
            phone_number=251911110010,
        )
        organizer_approve(organizer_id=owner.id, reviewed_by=admin)
        organizer_approve(organizer_id=other.id, reviewed_by=admin)
        account = pos_account_create(
            organizer_user=owner.user,
            username="door_one",
            email="Door@Example.com",
            password=PASSWORD,
        )
        assert account.organizer_id == owner.id
        assert account.user.email == "door@example.com"
        assert account.user.is_active is True
        assert _role_codes(account.user) == {"pos"}
        with pytest.raises(Http404):
            pos_account_set_active(pos_account_id=account.id, organizer_user=other.user, is_active=False)
        closed = pos_account_set_active(pos_account_id=account.id, organizer_user=owner.user, is_active=False)
        assert closed.user.is_active is False

    def test_approved_organizer_creates_a_scanner(self):
        admin = _admin()
        owner = organizer_register(
            username="org_scan",
            email="org_scan@example.com",
            password=PASSWORD,
            name="Gate",
            phone_number=251911110011,
        )
        organizer_approve(organizer_id=owner.id, reviewed_by=admin)
        account = scanner_account_create(
            organizer_user=owner.user,
            username="gate_one",
            email="gate_one@example.com",
            password=PASSWORD,
        )
        assert account.organizer_id == owner.id
        assert _role_codes(account.user) == {"scanner"}

    def test_admin_creates_pos_and_scanner_for_an_organizer(self):
        admin = _admin()
        owner = organizer_register(
            username="org_admin_staff",
            email="org_admin_staff@example.com",
            password=PASSWORD,
            name="Admin Staff Hall",
            phone_number=251911110013,
        )
        organizer_approve(organizer_id=owner.id, reviewed_by=admin)
        pos = pos_account_create(
            organizer_user=admin,
            organizer_id=owner.id,
            username="admin_pos",
            email="admin_pos@example.com",
            password=PASSWORD,
        )
        scanner = scanner_account_create(
            organizer_user=admin,
            organizer_id=owner.id,
            username="admin_scan",
            email="admin_scan@example.com",
            password=PASSWORD,
        )
        assert pos.organizer_id == owner.id
        assert scanner.organizer_id == owner.id
        assert _role_codes(pos.user) == {"pos"}
        assert _role_codes(scanner.user) == {"scanner"}
        closed = pos_account_set_active(pos_account_id=pos.id, organizer_user=admin, is_active=False)
        assert closed.user.is_active is False

    def test_organizer_can_rename_the_profile(self):
        profile = organizer_register(
            username="org_name",
            email="org_name@example.com",
            password=PASSWORD,
            name="Old Name",
            phone_number=251911110012,
        )
        updated = organizer_update(organizer_user=profile.user, name="New Name")
        assert updated.name == "New Name"
        with pytest.raises(Http404):
            organizer_update(organizer_user=_admin(), name="Nope")
