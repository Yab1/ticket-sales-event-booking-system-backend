from decimal import ROUND_HALF_UP, Decimal

from rest_framework import serializers

_CENTS = Decimal("0.01")


class MinorAmountField(serializers.Field):
    """Decimal string on the wire, integer minor units in Python."""

    def __init__(self, *, min_minor: int = 0, **kwargs):
        self.min_minor = min_minor
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        try:
            amount = Decimal(str(data))
        except Exception as exc:
            raise serializers.ValidationError("Enter a decimal amount.") from exc
        if amount != amount.quantize(_CENTS):
            raise serializers.ValidationError("Use at most two decimal places.")
        minor = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
        if minor < self.min_minor:
            least = (Decimal(self.min_minor) / Decimal(100)).quantize(_CENTS)
            raise serializers.ValidationError(f"Amount must be at least {least:.2f}.")
        return minor

    def to_representation(self, value):
        if value is None:
            return None
        amount = (Decimal(int(value)) / Decimal(100)).quantize(_CENTS)
        return f"{amount:.2f}"
