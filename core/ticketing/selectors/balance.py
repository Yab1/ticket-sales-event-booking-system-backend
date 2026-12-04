from uuid import UUID

from django.db.models import Sum

from core.ticketing.models import FinancialTransaction, PayoutRequest


def organizer_balance(*, organizer_id: UUID) -> dict[str, int]:
    """Ledger sum, and the amount still available to request.

    Available balance subtracts pending payout requests. Approved payouts are
    already debits in the ledger. Rejected requests are neither.
    """
    ledger = ledger_minor(organizer_id=organizer_id)
    pending = pending_payout_minor(organizer_id=organizer_id)
    return {"ledger_minor": ledger, "available_minor": ledger - pending}


def ledger_minor(*, organizer_id: UUID) -> int:
    total = FinancialTransaction.objects.filter(organizer_id=organizer_id).aggregate(total=Sum("amount_minor"))
    return total["total"] or 0


def pending_payout_minor(*, organizer_id: UUID, exclude_request_id: UUID | None = None) -> int:
    pending = PayoutRequest.objects.filter(organizer_id=organizer_id, status=PayoutRequest.Status.PENDING)
    if exclude_request_id is not None:
        pending = pending.exclude(pk=exclude_request_id)
    total = pending.aggregate(total=Sum("amount_minor"))
    return total["total"] or 0
