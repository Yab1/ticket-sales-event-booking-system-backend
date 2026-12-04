from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from core.ticketing.models import Event
from core.ticketing.serializers.money import MinorAmountField


@extend_schema_serializer(component_name="EventOutput")
class EventOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    reference_id = serializers.CharField()
    organizer_id = serializers.UUIDField()
    title = serializers.CharField()
    description = serializers.CharField()
    category = serializers.CharField()
    venue = serializers.CharField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    status = serializers.CharField()
    cover_image = serializers.ImageField(required=False, allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


@extend_schema_serializer(component_name="EventCreateInput")
class EventCreateInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField()
    category = serializers.ChoiceField(choices=Event.Category.choices)
    venue = serializers.CharField(max_length=255)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    cover_image = serializers.ImageField(required=False, allow_null=True)


@extend_schema_serializer(component_name="EventUpdateInput")
class EventUpdateInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    description = serializers.CharField(required=False)
    category = serializers.ChoiceField(choices=Event.Category.choices, required=False)
    venue = serializers.CharField(max_length=255, required=False)
    starts_at = serializers.DateTimeField(required=False)
    ends_at = serializers.DateTimeField(required=False)
    cover_image = serializers.ImageField(required=False, allow_null=True)


class EventListQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Event.Status.choices, required=False)
    category = serializers.ChoiceField(choices=Event.Category.choices, required=False)
    title = serializers.CharField(required=False)
    order_by = serializers.ChoiceField(
        required=False,
        choices=["starts_at", "-starts_at", "created_at", "-created_at", "title", "-title"],
    )
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100)
    offset = serializers.IntegerField(required=False, min_value=0)


@extend_schema_serializer(component_name="TicketTypeOutput")
class TicketTypeOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    event_id = serializers.UUIDField()
    name = serializers.CharField()
    price = MinorAmountField(source="price_minor", min_minor=1)
    total_quantity = serializers.IntegerField()
    quantity_sold = serializers.IntegerField()
    quantity_reserved = serializers.IntegerField()
    sale_starts_at = serializers.DateTimeField()
    sale_ends_at = serializers.DateTimeField()
    max_per_purchase = serializers.IntegerField()


@extend_schema_serializer(component_name="TicketTypeCreateInput")
class TicketTypeCreateInputSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    name = serializers.CharField(max_length=100)
    price = MinorAmountField(min_minor=1)
    total_quantity = serializers.IntegerField(min_value=1)
    sale_starts_at = serializers.DateTimeField()
    sale_ends_at = serializers.DateTimeField()
    max_per_purchase = serializers.IntegerField(min_value=1)


@extend_schema_serializer(component_name="TicketTypeUpdateInput")
class TicketTypeUpdateInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100, required=False)
    price = MinorAmountField(min_minor=1, required=False)
    total_quantity = serializers.IntegerField(min_value=1, required=False)
    sale_starts_at = serializers.DateTimeField(required=False)
    sale_ends_at = serializers.DateTimeField(required=False)
    max_per_purchase = serializers.IntegerField(min_value=1, required=False)


class TicketTypeListQuerySerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100)
    offset = serializers.IntegerField(required=False, min_value=0)
