from django.core.cache import cache
from django.db import transaction

from core.ticketing.constants import CACHE_NAMESPACE


def bust_ticketing_cache() -> None:
    """Drop cached ticketing reads after the current transaction commits.

    The test cache has no pattern delete, so that backend is cleared immediately.
    pytest rolls the test transaction back, which would otherwise skip ``on_commit``.
    """

    def _run() -> None:
        delete_pattern = getattr(cache, "delete_pattern", None)
        if delete_pattern is None:
            cache.clear()
            return
        delete_pattern(f"*{CACHE_NAMESPACE}*")

    if getattr(cache, "delete_pattern", None) is None:
        _run()
        return
    transaction.on_commit(_run)
