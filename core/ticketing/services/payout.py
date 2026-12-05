from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone

from core.common.exceptions import ConflictError
from core.ticketing.models import FinancialTransaction, Organizer, PayoutAccount, PayoutRequest
from core.ticketing.selectors.balance import ledger_minor, organizer_balance, pending_payout_minor
from core.ticketing.selectors.organizer import organizer_for_user
from core.ticketing.selectors.payout_account import payout_account_for_organizer
from core.users.models import User


def payout_account_create(
    *,
    organizer_user: User,
    holder_name: str,
    provider: str,
    account_number: str,
) -> PayoutAccount:
    profile = _approved_organizer(organizer_user=organizer_user)
    account = PayoutAccount(
        organizer=profile,
        holder_name=_required(holder_name, "holder_name", "The account holder name is required."),
        provider=_required(provider, "provider", "The provider is required."),
        account_number=_required(account_number, "account_number", "The account number is required."),
        created_by=organizer_user,
        updated_by=organizer_user,
    )
    account.full_clean()
    account.save()
    return account


@transaction.atomic
def payout_account_update(*, payout_account_id: UUID, organizer_user: User, data: dict[str, Any]) -> PayoutAccount:
    _approved_organizer(organizer_user=organizer_user)
    account = payout_account_for_organizer(
        payout_account_id=payout_account_id,
        organizer_user=organizer_user,
    )
    locked = PayoutAccount.objects.select_for_update().get(pk=account.pk)
    if "holder_name" in data:
        locked.holder_name = _required(data["holder_name"], "holder_name", "The account holder name is required.")
    if "provider" in data:
        locked.provider = _required(data["provider"], "provider", "The provider is required.")
    if "account_number" in data:
        locked.account_number = _required(
            data["account_number"],
            "account_number",
            "The account number is required.",
        )
    if "is_active" in data:
        locked.is_active = bool(data["is_active"])
    locked.updated_by = organizer_user
    locked.full_clean()
    locked.save()
    return locked


@transaction.atomic
def payout_request_create(*, organizer_user: User, payout_account_id: UUID, amount_minor: int) -> PayoutRequest:
    """Lock the organizer, then reserve amount_minor against the available balance."""
    if not isinstance(amount_minor, int) or isinstance(amount_minor, bool) or amount_minor < 1:
        raise ValidationError({"amount_minor": "A payout amount must be at least 1."})
    profile = _approved_organizer(organizer_user=organizer_user)
    account = payout_account_for_organizer(payout_account_id=payout_account_id, organizer_user=organizer_user)
    locked = Organizer.objects.select_for_update().get(pk=profile.pk)
    if account.organizer_id != locked.id:
        raise ValidationError({"payout_account": "The payout account must belong to the organizer."})
    if not account.is_active:
        raise ValidationError({"payout_account": "This payout account is inactive."})
    available = ledger_minor(organizer_id=locked.id) - pending_payout_minor(organizer_id=locked.id)
    if amount_minor > available:
        raise ValidationError({"amount_minor": "Amount exceeds the available balance."})
    if PayoutRequest.objects.filter(organizer=locked, status=PayoutRequest.Status.PENDING).exists():
        raise ConflictError("This organizer already has a pending payout request.", "payout_already_pending")
    request = PayoutRequest(
        organizer=locked,
        payout_account=account,
        amount_minor=amount_minor,
        status=PayoutRequest.Status.PENDING,
    )
    try:
        with transaction.atomic():
            request.full_clean()
            request.save()
    except ValidationError as exc:
        if _unique_conflict(exc):
            raise ConflictError(
                "This organizer already has a pending payout request.",
                "payout_already_pending",
            ) from exc
        raise
    except IntegrityError as exc:
        raise ConflictError(
            "This organizer already has a pending payout request.",
            "payout_already_pending",
        ) from exc
    return request


@transaction.atomic
def payout_request_approve(*, payout_request_id: UUID, reviewed_by: User, admin_note: str = "") -> PayoutRequest:
    """Lock the organizer again and re-check the balance before posting the debit."""
    request = _pending_request(payout_request_id)
    Organizer.objects.select_for_update().get(pk=request.organizer_id)
    request = PayoutRequest.objects.select_for_update(of=("self",)).select_related("payout_account").get(pk=request.pk)
    if request.status != PayoutRequest.Status.PENDING:
        raise ValidationError({"status": "Only a pending payout can be reviewed."})
    if request.payout_account.organizer_id != request.organizer_id:
        raise ValidationError({"payout_account": "The payout account must belong to the organizer."})
    if not request.payout_account.is_active:
        raise ValidationError({"payout_account": "This payout account is inactive."})
    still_available = ledger_minor(organizer_id=request.organizer_id) - pending_payout_minor(
        organizer_id=request.organizer_id,
        exclude_request_id=request.id,
    )
    if request.amount_minor > still_available:
        raise ValidationError({"amount_minor": "Amount exceeds the available balance."})
    _post_payout(request)
    return _review(
        request=request,
        status=PayoutRequest.Status.APPROVED,
        reviewed_by=reviewed_by,
        admin_note=admin_note,
    )


@transaction.atomic
def payout_request_reject(*, payout_request_id: UUID, reviewed_by: User, admin_note: str = "") -> PayoutRequest:
    """Reject a request. The ledger is unchanged."""
    request = _pending_request(payout_request_id)
    Organizer.objects.select_for_update().get(pk=request.organizer_id)
    request = PayoutRequest.objects.select_for_update().get(pk=request.pk)
    if request.status != PayoutRequest.Status.PENDING:
        raise ValidationError({"status": "Only a pending payout can be reviewed."})
    return _review(
        request=request,
        status=PayoutRequest.Status.REJECTED,
        reviewed_by=reviewed_by,
        admin_note=admin_note,
    )


def balance_for_organizer(*, organizer_user: User) -> dict[str, int]:
    profile = organizer_for_user(user=organizer_user)
    return organizer_balance(organizer_id=profile.id)


def _post_payout(request: PayoutRequest) -> None:
    payout = FinancialTransaction(
        organizer_id=request.organizer_id,
        kind=FinancialTransaction.Kind.PAYOUT,
        amount_minor=-request.amount_minor,
        payout_request=request,
    )
    try:
        with transaction.atomic():
            payout.full_clean()
            payout.save()
    except IntegrityError as exc:
        raise ConflictError("This payout was already recorded.", "payout_already_recorded") from exc


def _review(*, request: PayoutRequest, status: str, reviewed_by: User, admin_note: str) -> PayoutRequest:
    request.status = status
    request.admin_note = admin_note.strip()
    request.reviewed_by = reviewed_by
    request.reviewed_at = timezone.now()
    request.full_clean()
    request.save(update_fields=["status", "admin_note", "reviewed_by", "reviewed_at", "updated_at"])
    return request


def _pending_request(payout_request_id: UUID) -> PayoutRequest:
    try:
        return PayoutRequest.objects.get(pk=payout_request_id)
    except PayoutRequest.DoesNotExist as exc:
        raise Http404("Payout request not found.") from exc


def _approved_organizer(*, organizer_user: User) -> Organizer:
    profile = organizer_for_user(user=organizer_user)
    if profile.status != Organizer.Status.APPROVED:
        raise ValidationError({"organizer": "Only an approved organizer can request a payout."})
    return profile


def _unique_conflict(exc: ValidationError) -> bool:
    for errors in getattr(exc, "error_dict", {}).values():
        for error in errors:
            if getattr(error, "code", None) == "unique":
                return True
    return False


def _required(value: str, field: str, message: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError({field: message})
    return cleaned
