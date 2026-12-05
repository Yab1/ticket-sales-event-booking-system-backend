from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from core.ticketing.models import PayoutRequest
from core.ticketing.serializers.money import MinorAmountField


@extend_schema_serializer(component_name="BalanceOutput")
class BalanceOutputSerializer(serializers.Serializer):
    ledger = MinorAmountField(source="ledger_minor")
    available = MinorAmountField(source="available_minor")


@extend_schema_serializer(component_name="PayoutAccountOutput")
class PayoutAccountOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizer_id = serializers.UUIDField()
    holder_name = serializers.CharField()
    provider = serializers.CharField()
    account_number = serializers.CharField()
    is_active = serializers.BooleanField()


@extend_schema_serializer(component_name="PayoutAccountCreateInput")
class PayoutAccountCreateInputSerializer(serializers.Serializer):
    holder_name = serializers.CharField(max_length=255)
    provider = serializers.CharField(max_length=255)
    account_number = serializers.CharField(max_length=64)


@extend_schema_serializer(component_name="PayoutAccountUpdateInput")
class PayoutAccountUpdateInputSerializer(serializers.Serializer):
    holder_name = serializers.CharField(max_length=255, required=False)
    provider = serializers.CharField(max_length=255, required=False)
    account_number = serializers.CharField(max_length=64, required=False)
    is_active = serializers.BooleanField(required=False)


@extend_schema_serializer(component_name="PayoutRequestOutput")
class PayoutRequestOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    reference_id = serializers.CharField()
    organizer_id = serializers.UUIDField()
    organizer_name = serializers.CharField(source="organizer.name")
    organizer_reference_id = serializers.CharField(source="organizer.reference_id")
    payout_account_id = serializers.UUIDField()
    amount = MinorAmountField(source="amount_minor", min_minor=1)
    status = serializers.CharField()
    admin_note = serializers.CharField()
    reviewed_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()


@extend_schema_serializer(component_name="PayoutRequestCreateInput")
class PayoutRequestCreateInputSerializer(serializers.Serializer):
    payout_account_id = serializers.UUIDField()
    amount = MinorAmountField(min_minor=1)


@extend_schema_serializer(component_name="PayoutReviewInput")
class PayoutReviewInputSerializer(serializers.Serializer):
    admin_note = serializers.CharField(required=False, allow_blank=True, default="")


class PayoutRequestListQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=PayoutRequest.Status.choices, required=False)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100)
    offset = serializers.IntegerField(required=False, min_value=0)


@extend_schema_serializer(component_name="PlatformSettingsOutput")
class PlatformSettingsOutputSerializer(serializers.Serializer):
    fee_rate_bps = serializers.IntegerField()
    updated_at = serializers.DateTimeField(allow_null=True)


@extend_schema_serializer(component_name="PlatformSettingsUpdateInput")
class PlatformSettingsUpdateInputSerializer(serializers.Serializer):
    fee_rate_bps = serializers.IntegerField(min_value=0, max_value=10_000)


@extend_schema_serializer(component_name="DashboardOutput")
class DashboardOutputSerializer(serializers.Serializer):
    organizers_pending = serializers.IntegerField(required=False)
    events = serializers.IntegerField(required=False)
    bookings = serializers.IntegerField(required=False)
    payouts_pending = serializers.IntegerField(required=False)
    sales = serializers.IntegerField(required=False)
    check_ins = serializers.IntegerField(required=False)
    tickets = serializers.IntegerField(required=False)
    ledger = MinorAmountField(source="ledger_minor", required=False)
    available = MinorAmountField(source="available_minor", required=False)
