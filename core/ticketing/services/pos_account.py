from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from core.ticketing.models import Organizer, PosAccount
from core.ticketing.selectors.organizer import organizer_for_user
from core.ticketing.selectors.pos_account import pos_account_for_organizer
from core.ticketing.services.login_user import login_user_create
from core.ticketing.services.roles import assign_product_role
from core.users.models import User


@transaction.atomic
def pos_account_create(
    *,
    organizer_user: User,
    username: str,
    email: str,
    password: str,
    phone_number: int | None = None,
) -> PosAccount:
    profile = _approved_organizer(organizer_user=organizer_user)
    user = login_user_create(
        username=username,
        email=email,
        password=password,
        phone_number=phone_number,
    )
    assign_product_role(user=user, role_code="pos", assigned_by=organizer_user)
    account = PosAccount(user=user, organizer=profile, created_by=organizer_user, updated_by=organizer_user)
    account.full_clean()
    account.save()
    return account


@transaction.atomic
def pos_account_set_active(*, pos_account_id: UUID, organizer_user: User, is_active: bool) -> PosAccount:
    account = pos_account_for_organizer(pos_account_id=pos_account_id, organizer_user=organizer_user)
    account.user.is_active = is_active
    account.user.save(update_fields=["is_active", "updated_at"])
    account.updated_by = organizer_user
    account.save(update_fields=["updated_by", "updated_at"])
    return account


def _approved_organizer(*, organizer_user: User) -> Organizer:
    profile = organizer_for_user(user=organizer_user)
    if profile.status != Organizer.Status.APPROVED:
        raise ValidationError({"organizer": "Only an approved organizer can manage point-of-sale accounts."})
    return profile
