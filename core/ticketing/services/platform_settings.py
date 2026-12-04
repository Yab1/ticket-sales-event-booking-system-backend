from django.core.exceptions import ValidationError
from django.db import transaction

from core.ticketing.models import PlatformSettings
from core.ticketing.services.cache import bust_ticketing_cache
from core.users.models import User


def platform_settings_state() -> dict:
    row = PlatformSettings.objects.order_by("created_at").first()
    if row is None:
        return {"fee_rate_bps": 0, "updated_at": None}
    return {"fee_rate_bps": row.fee_rate_bps, "updated_at": row.updated_at}


@transaction.atomic
def platform_settings_update(*, fee_rate_bps: int, updated_by: User) -> dict:
    if not isinstance(fee_rate_bps, int) or isinstance(fee_rate_bps, bool) or not 0 <= fee_rate_bps <= 10_000:
        raise ValidationError({"fee_rate_bps": "The fee rate must be from 0 to 10000 basis points."})
    row = PlatformSettings.objects.select_for_update().order_by("created_at").first()
    if row is None:
        row = PlatformSettings(fee_rate_bps=fee_rate_bps, created_by=updated_by, updated_by=updated_by)
    else:
        row.fee_rate_bps = fee_rate_bps
        row.updated_by = updated_by
    row.full_clean()
    row.save()
    bust_ticketing_cache()
    return {"fee_rate_bps": row.fee_rate_bps, "updated_at": row.updated_at}
