from django.core.exceptions import ObjectDoesNotExist
from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from core.api.utils import inline_serializer
from core.ticketing.models import Booking, Payment, Ticket
from core.ticketing.serializers.money import MinorAmountField


def _payment(obj):
    try:
        return obj.payment
    except ObjectDoesNotExist:
        return None


@extend_schema_serializer(component_name="BookingItemOutput")
class BookingItemOutputSerializer(serializers.Serializer):
    ticket_type_id = serializers.UUIDField()
    quantity = serializers.IntegerField()
    unit_price = MinorAmountField(source="unit_price_minor", min_minor=1)
    line_total = MinorAmountField(source="line_total_minor", min_minor=1)


@extend_schema_serializer(component_name="PaymentOutput")
class PaymentOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    amount = MinorAmountField(source="amount_minor", min_minor=1)
    method = serializers.CharField()
    status = serializers.CharField()
    processed_at = serializers.DateTimeField(allow_null=True)


@extend_schema_serializer(component_name="BookingOutput")
class BookingOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    reference_id = serializers.CharField()
    event_id = serializers.UUIDField()
    event_title = serializers.CharField(source="event.title")
    event_reference_id = serializers.CharField(source="event.reference_id")
    channel = serializers.CharField()
    status = serializers.CharField()
    buyer_name = serializers.CharField()
    buyer_phone = serializers.CharField()
    gross = MinorAmountField(source="gross_minor", min_minor=1)
    platform_fee = MinorAmountField(source="platform_fee_minor")
    fee_rate_bps = serializers.IntegerField()
    expires_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    items = BookingItemOutputSerializer(many=True)
    payment = serializers.SerializerMethodField()

    def get_payment(self, obj):
        payment = _payment(obj)
        if payment is None:
            return None
        return PaymentOutputSerializer(payment).data


class BookingListQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Booking.Status.choices, required=False)
    event_id = serializers.UUIDField(required=False)
    q = serializers.CharField(required=False, allow_blank=True)
    scope = serializers.ChoiceField(required=False, choices=["mine", "hosted"])
    order_by = serializers.ChoiceField(required=False, choices=["created_at", "-created_at"])
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100)
    offset = serializers.IntegerField(required=False, min_value=0)


@extend_schema_serializer(component_name="BookingCreateInput")
class BookingCreateInputSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    items = inline_serializer(
        name="BookingCreateItem",
        many=True,
        fields={
            "ticket_type_id": serializers.UUIDField(),
            "quantity": serializers.IntegerField(min_value=1),
        },
    )


@extend_schema_serializer(component_name="PosSaleCreateInput")
class PosSaleCreateInputSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    buyer_name = serializers.CharField(required=False, allow_blank=True, default="")
    buyer_phone = serializers.CharField(required=False, allow_blank=True, default="")
    items = inline_serializer(
        name="PosSaleCreateItem",
        many=True,
        fields={
            "ticket_type_id": serializers.UUIDField(),
            "quantity": serializers.IntegerField(min_value=1),
        },
    )


@extend_schema_serializer(component_name="PaymentSimulateInput")
class PaymentSimulateInputSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=[Payment.Status.SUCCEEDED, Payment.Status.FAILED])


@extend_schema_serializer(component_name="TicketOutput")
class TicketOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    reference_id = serializers.CharField()
    qr_token = serializers.CharField()
    event_id = serializers.UUIDField()
    booking_id = serializers.UUIDField()
    status = serializers.CharField()
    issued_at = serializers.DateTimeField()


class TicketListQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Ticket.Status.choices, required=False)
    event_id = serializers.UUIDField(required=False)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100)
    offset = serializers.IntegerField(required=False, min_value=0)


@extend_schema_serializer(component_name="TicketCheckInInput")
class TicketCheckInInputSerializer(serializers.Serializer):
    code = serializers.CharField()


@extend_schema_serializer(component_name="TicketCheckInOutput")
class TicketCheckInOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    ticket_id = serializers.UUIDField()
    ticket_reference_id = serializers.CharField(source="ticket.reference_id")
    event_id = serializers.UUIDField()
    event_reference_id = serializers.CharField(source="event.reference_id")
    event_title = serializers.CharField(source="event.title")
    scanner_account_id = serializers.UUIDField()
    checked_in_at = serializers.DateTimeField()
