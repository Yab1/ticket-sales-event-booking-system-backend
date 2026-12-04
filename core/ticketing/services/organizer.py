from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.utils import timezone

from core.ticketing.models import Organizer
from core.ticketing.selectors.organizer import organizer_for_user
from core.ticketing.services.login_user import login_user_create
from core.ticketing.services.roles import assign_product_role
from core.users.models import User


@transaction.atomic
def organizer_register(
    *,
    username: str,
    email: str,
    password: str,
    name: str,
    phone_number: int | None = None,
) -> Organizer:
    """Create a pending organizer. The organizer role is granted only on approval."""
    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValidationError({"name": "An organization name is required."})
    user = login_user_create(
        username=username,
        email=email,
        password=password,
        phone_number=phone_number,
    )
    profile = Organizer(
        user=user,
        name=cleaned_name,
        status=Organizer.Status.PENDING,
        created_by=user,
        updated_by=user,
    )
    profile.full_clean()
    profile.save()
    return profile


def organizer_update(*, organizer_user: User, name: str) -> Organizer:
    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValidationError({"name": "An organization name is required."})
    profile = organizer_for_user(user=organizer_user)
    profile.name = cleaned_name
    profile.updated_by = organizer_user
    profile.full_clean()
    profile.save(update_fields=["name", "updated_by", "updated_at"])
    return profile


@transaction.atomic
def organizer_approve(*, organizer_id: UUID, reviewed_by: User) -> Organizer:
    profile = _pending_organizer(organizer_id=organizer_id)
    profile.status = Organizer.Status.APPROVED
    profile.reviewed_by = reviewed_by
    profile.reviewed_at = timezone.now()
    profile.updated_by = reviewed_by
    profile.full_clean()
    profile.save()
    assign_product_role(user=profile.user, role_code="organizer", assigned_by=reviewed_by)
    return profile


@transaction.atomic
def organizer_reject(*, organizer_id: UUID, reviewed_by: User, rejection_note: str) -> Organizer:
    note = rejection_note.strip()
    if not note:
        raise ValidationError({"rejection_note": "A rejected organizer needs a note."})
    profile = _pending_organizer(organizer_id=organizer_id)
    profile.status = Organizer.Status.REJECTED
    profile.rejection_note = note
    profile.reviewed_by = reviewed_by
    profile.reviewed_at = timezone.now()
    profile.updated_by = reviewed_by
    profile.full_clean()
    profile.save()
    return profile


def _pending_organizer(*, organizer_id: UUID) -> Organizer:
    try:
        profile = Organizer.objects.select_for_update().select_related("user").get(pk=organizer_id)
    except Organizer.DoesNotExist as exc:
        raise Http404("Organizer not found.") from exc
    if profile.status != Organizer.Status.PENDING:
        raise ValidationError({"status": "Only a pending organizer can be reviewed."})
    return profile
