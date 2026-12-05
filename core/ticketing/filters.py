import django_filters
from django.db import models

from core.ticketing.models import Booking, Event, Organizer, PayoutRequest, Ticket


class EventFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=Event.Status.choices)
    category = django_filters.ChoiceFilter(choices=Event.Category.choices)
    title = django_filters.CharFilter(field_name="title", lookup_expr="icontains")
    order_by = django_filters.OrderingFilter(
        fields=[("starts_at", "starts_at"), ("created_at", "created_at"), ("title", "title")],
    )

    class Meta:
        model = Event
        fields = []


class BookingFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=Booking.Status.choices)
    event_id = django_filters.UUIDFilter(field_name="event_id")
    q = django_filters.CharFilter(method="filter_q")
    order_by = django_filters.OrderingFilter(fields=[("created_at", "created_at")])

    class Meta:
        model = Booking
        fields = []

    def filter_q(self, queryset, name, value):
        text = (value or "").strip()
        if not text:
            return queryset
        return queryset.filter(
            models.Q(reference_id__icontains=text)
            | models.Q(buyer_name__icontains=text)
            | models.Q(buyer_phone__icontains=text)
        )


class TicketFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=Ticket.Status.choices)
    event_id = django_filters.UUIDFilter(field_name="event_id")

    class Meta:
        model = Ticket
        fields = []


class OrganizerFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=Organizer.Status.choices)

    class Meta:
        model = Organizer
        fields = []


class PayoutRequestFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=PayoutRequest.Status.choices)

    class Meta:
        model = PayoutRequest
        fields = []
