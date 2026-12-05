from django.urls import path

from core.ticketing.apis.account import (
    PosAccountCreateApi,
    PosAccountListApi,
    PosAccountUpdateApi,
    PosAssignmentApi,
    ScannerAccountCreateApi,
    ScannerAccountListApi,
    ScannerAccountUpdateApi,
    ScannerAssignmentApi,
)
from core.ticketing.apis.booking import BookingCreateApi, BookingGetApi, BookingListApi
from core.ticketing.apis.event import (
    EventCancelApi,
    EventCreateApi,
    EventGetApi,
    EventListApi,
    EventPublishApi,
    EventUpdateApi,
)
from core.ticketing.apis.organizer import (
    OrganizerApproveApi,
    OrganizerListApi,
    OrganizerMeApi,
    OrganizerMeUpdateApi,
    OrganizerRejectApi,
)
from core.ticketing.apis.payment import PaymentCreateApi, PaymentSimulateApi
from core.ticketing.apis.payout import (
    BalanceApi,
    PayoutAccountCreateApi,
    PayoutAccountListApi,
    PayoutAccountUpdateApi,
    PayoutRequestApproveApi,
    PayoutRequestCreateApi,
    PayoutRequestListApi,
    PayoutRequestRejectApi,
)
from core.ticketing.apis.platform import DashboardApi, PlatformSettingsApi, PlatformSettingsUpdateApi
from core.ticketing.apis.pos_sale import PosSaleCreateApi, PosSaleListApi
from core.ticketing.apis.profile import ProfileUpdateApi
from core.ticketing.apis.register import AttendeeRegisterApi, OrganizerRegisterApi
from core.ticketing.apis.ticket import CheckInListApi, TicketCheckInApi, TicketListApi
from core.ticketing.apis.ticket_type import TicketTypeCreateApi, TicketTypeListApi, TicketTypeUpdateApi

app_name = "ticketing"

urlpatterns = [
    path("ticketing/attendees/register/", AttendeeRegisterApi.as_view(), name="attendee-register"),
    path("ticketing/organizers/register/", OrganizerRegisterApi.as_view(), name="organizer-register"),
    path("ticketing/profile/", ProfileUpdateApi.as_view(), name="profile-update"),
    path("ticketing/events/", EventListApi.as_view(), name="event-list"),
    path("ticketing/events/create/", EventCreateApi.as_view(), name="event-create"),
    path("ticketing/events/<str:id>/", EventGetApi.as_view(), name="event-get"),
    path("ticketing/events/<uuid:id>/update/", EventUpdateApi.as_view(), name="event-update"),
    path("ticketing/events/<uuid:id>/publish/", EventPublishApi.as_view(), name="event-publish"),
    path("ticketing/events/<uuid:id>/cancel/", EventCancelApi.as_view(), name="event-cancel"),
    path("ticketing/ticket-types/", TicketTypeListApi.as_view(), name="ticket-type-list"),
    path("ticketing/ticket-types/create/", TicketTypeCreateApi.as_view(), name="ticket-type-create"),
    path("ticketing/ticket-types/<uuid:id>/update/", TicketTypeUpdateApi.as_view(), name="ticket-type-update"),
    path("ticketing/bookings/", BookingListApi.as_view(), name="booking-list"),
    path("ticketing/bookings/create/", BookingCreateApi.as_view(), name="booking-create"),
    path("ticketing/bookings/<str:id>/", BookingGetApi.as_view(), name="booking-get"),
    path("ticketing/bookings/<uuid:id>/payments/", PaymentCreateApi.as_view(), name="payment-create"),
    path("ticketing/payments/<uuid:id>/simulate/", PaymentSimulateApi.as_view(), name="payment-simulate"),
    path("ticketing/pos-sales/", PosSaleListApi.as_view(), name="pos-sale-list"),
    path("ticketing/pos-sales/create/", PosSaleCreateApi.as_view(), name="pos-sale-create"),
    path("ticketing/tickets/", TicketListApi.as_view(), name="ticket-list"),
    path("ticketing/tickets/validate/", TicketCheckInApi.as_view(), name="ticket-validate"),
    path("ticketing/check-ins/", CheckInListApi.as_view(), name="check-in-list"),
    path("ticketing/organizers/me/", OrganizerMeApi.as_view(), name="organizer-me"),
    path("ticketing/organizers/me/update/", OrganizerMeUpdateApi.as_view(), name="organizer-me-update"),
    path("ticketing/organizers/", OrganizerListApi.as_view(), name="organizer-list"),
    path("ticketing/organizers/<uuid:id>/approve/", OrganizerApproveApi.as_view(), name="organizer-approve"),
    path("ticketing/organizers/<uuid:id>/reject/", OrganizerRejectApi.as_view(), name="organizer-reject"),
    path("ticketing/pos-accounts/", PosAccountListApi.as_view(), name="pos-account-list"),
    path("ticketing/pos-accounts/create/", PosAccountCreateApi.as_view(), name="pos-account-create"),
    path("ticketing/pos-accounts/<uuid:id>/update/", PosAccountUpdateApi.as_view(), name="pos-account-update"),
    path("ticketing/scanner-accounts/", ScannerAccountListApi.as_view(), name="scanner-account-list"),
    path("ticketing/scanner-accounts/create/", ScannerAccountCreateApi.as_view(), name="scanner-account-create"),
    path(
        "ticketing/scanner-accounts/<uuid:id>/update/",
        ScannerAccountUpdateApi.as_view(),
        name="scanner-account-update",
    ),
    path("ticketing/pos-assignments/create/", PosAssignmentApi.as_view(), name="pos-assignment-create"),
    path("ticketing/scanner-assignments/create/", ScannerAssignmentApi.as_view(), name="scanner-assignment-create"),
    path("ticketing/balance/", BalanceApi.as_view(), name="balance"),
    path("ticketing/payout-accounts/", PayoutAccountListApi.as_view(), name="payout-account-list"),
    path("ticketing/payout-accounts/create/", PayoutAccountCreateApi.as_view(), name="payout-account-create"),
    path("ticketing/payout-accounts/<uuid:id>/update/", PayoutAccountUpdateApi.as_view(), name="payout-account-update"),
    path("ticketing/payouts/", PayoutRequestListApi.as_view(), name="payout-list"),
    path("ticketing/payouts/create/", PayoutRequestCreateApi.as_view(), name="payout-create"),
    path("ticketing/payouts/<uuid:id>/approve/", PayoutRequestApproveApi.as_view(), name="payout-approve"),
    path("ticketing/payouts/<uuid:id>/reject/", PayoutRequestRejectApi.as_view(), name="payout-reject"),
    path("ticketing/platform-settings/", PlatformSettingsApi.as_view(), name="platform-settings"),
    path("ticketing/platform-settings/update/", PlatformSettingsUpdateApi.as_view(), name="platform-settings-update"),
    path("ticketing/dashboard/", DashboardApi.as_view(), name="dashboard"),
]
