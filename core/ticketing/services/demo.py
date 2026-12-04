from datetime import timedelta
from pathlib import Path

from django.core.files import File
from django.db import transaction
from django.utils import timezone

from core.ticketing.demo import (
    DEMO_ADMIN_EMAIL,
    DEMO_ATTENDEE_EMAIL,
    DEMO_ORGANIZER_EMAIL,
    DEMO_PASSWORD,
    DEMO_POS_EMAIL,
    DEMO_SCANNER_EMAIL,
)
from core.ticketing.models import Booking, Event, Payment, PosAccount, ScannerAccount, TicketType
from core.ticketing.services.administrator import administrator_create
from core.ticketing.services.assignment import event_pos_assign, event_scanner_assign
from core.ticketing.services.attendee import attendee_register
from core.ticketing.services.booking import booking_create
from core.ticketing.services.event import event_create, event_publish
from core.ticketing.services.organizer import organizer_approve, organizer_register
from core.ticketing.services.payment import payment_create, payment_simulate
from core.ticketing.services.payout import payout_account_create
from core.ticketing.services.platform_settings import platform_settings_update
from core.ticketing.services.pos_account import pos_account_create
from core.ticketing.services.scanner_account import scanner_account_create
from core.ticketing.services.ticket_type import ticket_type_create
from core.users.models import User

SEED_ASSETS = Path(__file__).resolve().parents[1] / "seed_assets"

# Keep "Addis Jazz Night" as the first title so existing seed tests stay stable.
DEMO_EVENTS = (
    {
        "title": "Addis Jazz Night",
        "description": (
            "An intimate evening of Ethiopian jazz and contemporary grooves at Alliance "
            "Ethio-Française, featuring local vocalists and a live house band."
        ),
        "category": Event.Category.CONCERT,
        "venue": "Alliance Ethio-Française, Addis Ababa",
        "cover": "ethiopian-live-music-concert.jpg",
        "days_ahead": 18,
        "duration_hours": 3,
        "tickets": (
            ("Regular", 50_000, 120),
            ("VIP", 120_000, 40),
        ),
    },
    {
        "title": "Addis Tech Summit",
        "description": (
            "A full-day technology and innovation conference for builders, founders, and "
            "product teams shaping Ethiopia's digital economy."
        ),
        "category": Event.Category.CONFERENCE,
        "venue": "Skylight Hotel, Addis Ababa",
        "cover": "ethiopian-tech-conference.jpg",
        "days_ahead": 25,
        "duration_hours": 8,
        "tickets": (
            ("General Admission", 75_000, 300),
            ("Pro Pass", 150_000, 80),
        ),
    },
    {
        "title": "Founders Circle Meetup",
        "description": (
            "A curated networking evening for Ethiopian founders, operators, and early-stage "
            "investors hosted at iceaddis."
        ),
        "category": Event.Category.CONFERENCE,
        "venue": "iceaddis, Kazanchis",
        "cover": "ethiopian-startup-meetup.jpg",
        "days_ahead": 12,
        "duration_hours": 3,
        "tickets": (
            ("Member", 25_000, 80),
            ("Guest", 40_000, 40),
        ),
    },
    {
        "title": "Meskel Cultural Festival",
        "description": (
            "Celebrate Demera season with music, dance, and community gatherings around "
            "Meskel Square under golden evening lights."
        ),
        "category": Event.Category.OTHER,
        "venue": "Meskel Square, Addis Ababa",
        "cover": "ethiopian-cultural-festival.jpg",
        "days_ahead": 40,
        "duration_hours": 5,
        "tickets": (
            ("Open Access", 15_000, 500),
            ("Front Circle", 45_000, 100),
        ),
    },
    {
        "title": "Merkato Food Fair",
        "description": (
            "A walk-through tasting fair featuring Ethiopian street favorites, specialty coffee, "
            "and regional dishes from across the country."
        ),
        "category": Event.Category.OTHER,
        "venue": "Friendship Park Pavilion, Addis Ababa",
        "cover": "ethiopian-food-market.jpg",
        "days_ahead": 16,
        "duration_hours": 6,
        "tickets": (
            ("Tasting Pass", 35_000, 250),
            ("Chef Table", 90_000, 30),
        ),
    },
    {
        "title": "Addis Stadium Night Race",
        "description": (
            "An evening athletics showcase with track events, community heats, and local "
            "running clubs competing under stadium lights."
        ),
        "category": Event.Category.SPORTS,
        "venue": "Addis Ababa Stadium",
        "cover": "ethiopian-sports-event.jpg",
        "days_ahead": 28,
        "duration_hours": 4,
        "tickets": (
            ("General Stand", 20_000, 800),
            ("Premium Seat", 60_000, 120),
        ),
    },
    {
        "title": "Bole Night Session",
        "description": (
            "A late-night DJ session in Bole with Afro-house, Ethio-electronic sets, and a "
            "premium club atmosphere."
        ),
        "category": Event.Category.CONCERT,
        "venue": "Club Aladdin, Bole",
        "cover": "ethiopian-nightlife-dj.jpg",
        "days_ahead": 9,
        "duration_hours": 5,
        "tickets": (
            ("Door Entry", 45_000, 200),
            ("Table", 250_000, 20),
        ),
    },
    {
        "title": "Product Leadership Workshop",
        "description": (
            "A hands-on workshop for Ethiopian product managers and team leads covering "
            "roadmap craft, discovery, and delivery habits."
        ),
        "category": Event.Category.WORKSHOP,
        "venue": "Hyatt Regency Addis Ababa",
        "cover": "ethiopian-business-workshop.jpg",
        "days_ahead": 21,
        "duration_hours": 6,
        "tickets": (
            ("Standard Seat", 95_000, 60),
            ("Team Pack", 320_000, 15),
        ),
    },
    {
        "title": "Contemporary Ethiopian Art Night",
        "description": (
            "An evening exhibition of contemporary Ethiopian painting, photography, and "
            "installation work with curator-led walkthroughs."
        ),
        "category": Event.Category.OTHER,
        "venue": "Modern Art Museum Gebre Kristos Desta Center",
        "cover": "ethiopian-art-exhibition.jpg",
        "days_ahead": 14,
        "duration_hours": 4,
        "tickets": (
            ("Gallery Entry", 30_000, 180),
            ("Curator Tour", 70_000, 40),
        ),
    },
    {
        "title": "Habesha Fashion Week",
        "description": (
            "A runway showcase celebrating Ethiopian designers, modern Habesha styling, and "
            "the next wave of Addis fashion houses."
        ),
        "category": Event.Category.OTHER,
        "venue": "Millennium Hall, Addis Ababa",
        "cover": "ethiopian-fashion-showcase.jpg",
        "days_ahead": 35,
        "duration_hours": 3,
        "tickets": (
            ("Runway Seat", 80_000, 220),
            ("Front Row", 180_000, 50),
        ),
    },
)


def seed_demo() -> str:
    """Create demo roles and a ten-event Ethiopian catalog with covers.

    Re-running is safe: existing accounts and event titles are left alone.
    """
    created_anything = False

    with transaction.atomic():
        _admin, organizer_user, attendee, created_accounts = _ensure_accounts()
        created_anything = created_anything or created_accounts

        events, created_events = _ensure_events(organizer_user=organizer_user)
        created_anything = created_anything or created_events

        created_booking = _ensure_sample_booking(
            attendee=attendee,
            organizer_user=organizer_user,
            event=events[0],
        )
        created_anything = created_anything or created_booking

    return "created" if created_anything else "already"


def _ensure_accounts() -> tuple[User, User, User, bool]:
    if User.objects.filter(email=DEMO_ADMIN_EMAIL).exists():
        admin = User.objects.get(email=DEMO_ADMIN_EMAIL)
        organizer_user = User.objects.get(email=DEMO_ORGANIZER_EMAIL)
        attendee = User.objects.get(email=DEMO_ATTENDEE_EMAIL)
        return admin, organizer_user, attendee, False

    admin = administrator_create(
        username="demo_admin",
        email=DEMO_ADMIN_EMAIL,
        password=DEMO_PASSWORD,
        phone_number=251911190001,
    )
    profile = organizer_register(
        username="demo_organizer",
        email=DEMO_ORGANIZER_EMAIL,
        password=DEMO_PASSWORD,
        name="Selam Live Events",
        phone_number=251911190002,
    )
    organizer_approve(organizer_id=profile.id, reviewed_by=admin)
    attendee = attendee_register(
        username="demo_attendee",
        email=DEMO_ATTENDEE_EMAIL,
        password=DEMO_PASSWORD,
        phone_number=251911190003,
    )
    platform_settings_update(fee_rate_bps=250, updated_by=admin)

    pos_account_create(
        organizer_user=profile.user,
        username="demo_pos",
        email=DEMO_POS_EMAIL,
        password=DEMO_PASSWORD,
        phone_number=251911190004,
    )
    scanner_account_create(
        organizer_user=profile.user,
        username="demo_scanner",
        email=DEMO_SCANNER_EMAIL,
        password=DEMO_PASSWORD,
        phone_number=251911190005,
    )
    payout_account_create(
        organizer_user=profile.user,
        holder_name="Selam Live Events",
        provider="Commercial Bank of Ethiopia",
        account_number="1000123456789",
    )
    return admin, profile.user, attendee, True


def _ensure_events(*, organizer_user: User) -> tuple[list[Event], bool]:
    created_anything = False
    events: list[Event] = []
    now = timezone.now()

    pos_account = PosAccount.objects.filter(user__email=DEMO_POS_EMAIL).first()
    scanner_account = ScannerAccount.objects.filter(user__email=DEMO_SCANNER_EMAIL).first()

    for spec in DEMO_EVENTS:
        existing = Event.objects.filter(title=spec["title"]).first()
        if existing is not None:
            if not existing.cover_image:
                _attach_cover(existing, spec["cover"])
                created_anything = True
            events.append(existing)
            continue

        starts = now + timedelta(days=spec["days_ahead"])
        ends = starts + timedelta(hours=spec["duration_hours"])
        cover_path = SEED_ASSETS / spec["cover"]
        with cover_path.open("rb") as handle:
            event = event_create(
                organizer_user=organizer_user,
                title=spec["title"],
                description=spec["description"],
                category=spec["category"],
                venue=spec["venue"],
                starts_at=starts,
                ends_at=ends,
                cover_image=File(handle, name=cover_path.name),
            )

        for name, price_minor, quantity in spec["tickets"]:
            ticket_type_create(
                event_id=event.id,
                organizer_user=organizer_user,
                name=name,
                price_minor=price_minor,
                total_quantity=quantity,
                sale_starts_at=now - timedelta(days=1),
                sale_ends_at=ends,
                max_per_purchase=6,
            )

        event = event_publish(event_id=event.id, organizer_user=organizer_user)

        if pos_account is not None:
            event_pos_assign(
                organizer_user=organizer_user,
                event_id=event.id,
                pos_account_id=pos_account.id,
            )
        if scanner_account is not None:
            event_scanner_assign(
                organizer_user=organizer_user,
                event_id=event.id,
                scanner_account_id=scanner_account.id,
            )

        events.append(event)
        created_anything = True

    return events, created_anything


def _attach_cover(event: Event, filename: str) -> None:
    cover_path = SEED_ASSETS / filename
    with cover_path.open("rb") as handle:
        event.cover_image.save(filename, File(handle, name=filename), save=True)


def _ensure_sample_booking(*, attendee: User, organizer_user: User, event: Event) -> bool:
    if Booking.objects.filter(status=Booking.Status.CONFIRMED).exists():
        return False

    ticket_type = TicketType.objects.filter(event=event).order_by("price_minor").first()
    if ticket_type is None:
        ticket_type = ticket_type_create(
            event_id=event.id,
            organizer_user=organizer_user,
            name="Regular",
            price_minor=50_000,
            total_quantity=20,
            sale_starts_at=timezone.now() - timedelta(days=1),
            sale_ends_at=event.ends_at,
            max_per_purchase=4,
        )

    booking = booking_create(
        attendee=attendee,
        event_id=event.id,
        items=[{"ticket_type_id": ticket_type.id, "quantity": 1}],
    )
    payment = payment_create(attendee=attendee, booking_id=booking.id)
    payment_simulate(attendee=attendee, payment_id=payment.id, outcome=Payment.Status.SUCCEEDED)
    return True
