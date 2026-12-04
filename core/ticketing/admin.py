from django.contrib import admin

from core.ticketing.models import (
    Booking,
    BookingItem,
    Event,
    EventPosAssignment,
    EventScannerAssignment,
    FinancialTransaction,
    Organizer,
    Payment,
    PayoutAccount,
    PayoutRequest,
    PlatformSettings,
    PosAccount,
    ScannerAccount,
    Ticket,
    TicketCheckIn,
    TicketType,
)

admin.site.register(
    [
        Organizer,
        PosAccount,
        ScannerAccount,
        Event,
        TicketType,
        EventPosAssignment,
        EventScannerAssignment,
        Booking,
        BookingItem,
        Payment,
        Ticket,
        TicketCheckIn,
        PlatformSettings,
        PayoutAccount,
        PayoutRequest,
        FinancialTransaction,
    ]
)
