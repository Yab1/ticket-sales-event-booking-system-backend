"""Fixed demo accounts. ``seed_demo`` creates them. The README prints the same values."""

DEMO_PASSWORD = "NotAWeakPassw0rd!"

DEMO_ADMIN_EMAIL = "admin@demo.test"
DEMO_ORGANIZER_EMAIL = "organizer@demo.test"
DEMO_ATTENDEE_EMAIL = "attendee@demo.test"
DEMO_POS_EMAIL = "pos@demo.test"
DEMO_SCANNER_EMAIL = "scanner@demo.test"

DEMO_ACCOUNTS = (
    ("administrator", "demo_admin", DEMO_ADMIN_EMAIL, 251911190001),
    ("organizer", "demo_organizer", DEMO_ORGANIZER_EMAIL, 251911190002),
    ("attendee", "demo_attendee", DEMO_ATTENDEE_EMAIL, 251911190003),
    ("pos", "demo_pos", DEMO_POS_EMAIL, 251911190004),
    ("scanner", "demo_scanner", DEMO_SCANNER_EMAIL, 251911190005),
)
