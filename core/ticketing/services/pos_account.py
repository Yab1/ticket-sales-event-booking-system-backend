from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404

from core.security.services import user_has_permission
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
    organizer_id: UUID | None = None,
) -> PosAccount:
    profile = _resolve_approved_organizer(actor=organizer_user, organizer_id=organizer_id)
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
    account = _pos_account_for_actor(pos_account_id=pos_account_id, actor=organizer_user)
    account.user.is_active = is_active
    account.user.save(update_fields=["is_active", "updated_at"])
    account.updated_by = organizer_user
    account.save(update_fields=["updated_by", "updated_at"])
    return account


def _pos_account_for_actor(*, pos_account_id: UUID, actor: User) -> PosAccount:
    if user_has_permission(user=actor, action="ticketing:event:list_all"):
        try:
            return PosAccount.objects.select_related("user", "organizer").get(pk=pos_account_id)
        except PosAccount.DoesNotExist as exc:
            raise Http404("Point-of-sale account not found.") from exc
    return pos_account_for_organizer(pos_account_id=pos_account_id, organizer_user=actor)


def _resolve_approved_organizer(*, actor: User, organizer_id: UUID | None) -> Organizer:
    if organizer_id is None:
        return _approved_organizer(organizer_user=actor)

    try:
        profile = Organizer.objects.select_related("user").get(pk=organizer_id)
    except Organizer.DoesNotExist as exc:
        raise Http404("Organizer not found.") from exc

    if profile.user_id != actor.id and not user_has_permission(
        user=actor, action="ticketing:event:list_all"
    ):
        raise ValidationError({"organizer_id": "You cannot manage staff for this organizer."})
    if profile.status != Organizer.Status.APPROVED:
        raise ValidationError({"organizer": "Only an approved organizer can receive staff accounts."})
    return profile


def _approved_organizer(*, organizer_user: User) -> Organizer:
    profile = organizer_for_user(user=organizer_user)
    if profile.status != Organizer.Status.APPROVED:
        raise ValidationError({"organizer": "Only an approved organizer can manage point-of-sale accounts."})
    return profile
