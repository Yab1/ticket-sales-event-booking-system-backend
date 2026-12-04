"""Non-enum ticketing values. Status and channel values live on the models."""

# One currency for the whole product. It is not a column: changing it would
# rewrite the meaning of every stored amount.
CURRENCY = "ETB"
MINOR_UNITS_PER_MAJOR = 100
OPENAPI_TAG_TICKETING = "ticketing"
CACHE_NAMESPACE = "ticketing"


def platform_fee_minor(*, gross_minor: int, fee_rate_bps: int) -> int:
    """Fee for one booking: floor(gross_minor * fee_rate_bps / 10000).

    Applied once to the booking gross, not once per ticket.
    250 basis points is 2.50%.
    """
    return (gross_minor * fee_rate_bps) // 10_000
