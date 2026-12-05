"""Permission codes for the five product roles.

The organizer role includes the point-of-sale and scanner codes so an organizer
can provision those accounts. The security service refuses to grant a role
whose codes the caller does not hold. A sale still requires a PosAccount row,
and a check-in still requires a ScannerAccount row.
"""

from core.security.registry import register_permission

PERMISSIONS: dict[str, str] = {
    "ticketing:profile:update": "Update own profile",
    "ticketing:event:list": "List visible events",
    "ticketing:event:list_all": "List every event",
    "ticketing:event:get": "Get an event",
    "ticketing:event:create": "Create an event",
    "ticketing:event:update": "Update an event",
    "ticketing:event:publish": "Publish an event",
    "ticketing:event:cancel": "Cancel an event",
    "ticketing:ticket_type:list": "List ticket types",
    "ticketing:ticket_type:create": "Create a ticket type",
    "ticketing:ticket_type:update": "Update a ticket type",
    "ticketing:booking:create": "Create a booking",
    "ticketing:booking:list": "List own bookings",
    "ticketing:booking:list_all": "List every booking",
    "ticketing:booking:get": "Get a booking",
    "ticketing:payment:create": "Start a simulated payment",
    "ticketing:payment:simulate": "Simulate a payment result",
    "ticketing:pos_sale:create": "Record a point-of-sale sale",
    "ticketing:pos_sale:list": "List own point-of-sale sales",
    "ticketing:ticket:list": "List accessible tickets",
    "ticketing:ticket:validate": "Validate and check in a ticket",
    "ticketing:check_in:list": "List check-ins",
    "ticketing:organizer:get": "Get own organizer profile",
    "ticketing:organizer:update": "Update own organizer profile",
    "ticketing:organizer:list": "List organizers",
    "ticketing:organizer:approve": "Approve an organizer",
    "ticketing:organizer:reject": "Reject an organizer",
    "ticketing:pos_account:create": "Create a point-of-sale account",
    "ticketing:pos_account:list": "List own point-of-sale accounts",
    "ticketing:pos_account:update": "Activate or deactivate a point-of-sale account",
    "ticketing:scanner_account:create": "Create a scanner account",
    "ticketing:scanner_account:list": "List own scanner accounts",
    "ticketing:scanner_account:update": "Activate or deactivate a scanner account",
    "ticketing:assignment:update": "Assign a point-of-sale or scanner account to an event",
    "ticketing:balance:get": "Get own balance",
    "ticketing:payout_account:create": "Register a payout account",
    "ticketing:payout_account:list": "List own payout accounts",
    "ticketing:payout_account:update": "Update own payout account",
    "ticketing:payout:create": "Submit a payout request",
    "ticketing:payout:list": "List own payout requests",
    "ticketing:payout:list_all": "List every payout request",
    "ticketing:payout:approve": "Approve a payout request",
    "ticketing:payout:reject": "Reject a payout request",
    "ticketing:platform_settings:get": "Get platform settings",
    "ticketing:platform_settings:update": "Update the platform fee",
    "ticketing:dashboard:get": "Get the role dashboard",
    "ticketing:user:list": "List platform accounts",
}

ATTENDEE_CODES = [
    "ticketing:profile:update",
    "ticketing:event:list",
    "ticketing:event:get",
    "ticketing:ticket_type:list",
    "ticketing:booking:create",
    "ticketing:booking:list",
    "ticketing:booking:get",
    "ticketing:payment:create",
    "ticketing:payment:simulate",
    "ticketing:ticket:list",
    "ticketing:dashboard:get",
]

POS_CODES = [
    "ticketing:profile:update",
    "ticketing:event:list",
    "ticketing:event:get",
    "ticketing:ticket_type:list",
    "ticketing:pos_sale:create",
    "ticketing:pos_sale:list",
    "ticketing:ticket:list",
    "ticketing:dashboard:get",
]

SCANNER_CODES = [
    "ticketing:profile:update",
    "ticketing:event:list",
    "ticketing:event:get",
    "ticketing:ticket:validate",
    "ticketing:check_in:list",
    "ticketing:dashboard:get",
]

ORGANIZER_CODES = list(
    dict.fromkeys(
        [
            "ticketing:profile:update",
            "ticketing:organizer:get",
            "ticketing:organizer:update",
            "ticketing:event:list",
            "ticketing:event:get",
            "ticketing:event:create",
            "ticketing:event:update",
            "ticketing:event:publish",
            "ticketing:event:cancel",
            "ticketing:ticket_type:list",
            "ticketing:ticket_type:create",
            "ticketing:ticket_type:update",
            "ticketing:pos_account:create",
            "ticketing:pos_account:list",
            "ticketing:pos_account:update",
            "ticketing:scanner_account:create",
            "ticketing:scanner_account:list",
            "ticketing:scanner_account:update",
            "ticketing:assignment:update",
            "ticketing:booking:list",
            "ticketing:ticket:list",
            "ticketing:check_in:list",
            "ticketing:balance:get",
            "ticketing:payout_account:create",
            "ticketing:payout_account:list",
            "ticketing:payout_account:update",
            "ticketing:payout:create",
            "ticketing:payout:list",
            "ticketing:dashboard:get",
            *POS_CODES,
            *SCANNER_CODES,
        ]
    )
)

ADMINISTRATOR_CODES = list(PERMISSIONS)


def register_ticketing_permissions() -> None:
    missing = set(ORGANIZER_CODES + ATTENDEE_CODES + POS_CODES + SCANNER_CODES) - set(PERMISSIONS)
    if missing:
        raise RuntimeError(f"Ticketing role codes are not in the catalog: {sorted(missing)}")
    for code, name in PERMISSIONS.items():
        register_permission(code=code, name=name)
