from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from core.ticketing.services import assign_product_role
from core.users.models import User

PASSWORD = "NotAWeakPassw0rd!"
_BASE = "/api/v1/ticketing"


def _admin() -> User:
    user = User.objects.create_user(
        username="flow_admin",
        email="flow_admin@example.com",
        password=PASSWORD,
        phone_number=251911180010,
    )
    assign_product_role(user=user, role_code="administrator", assigned_by=None)
    return user


def _auth(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.mark.django_db
def test_public_sale_check_in_and_payout():
    admin = _admin()
    guest = APIClient()

    attendee_response = guest.post(
        f"{_BASE}/attendees/register/",
        {
            "username": "flow_attendee",
            "email": "flow_attendee@example.com",
            "password": PASSWORD,
            "phone_number": 251911180012,
        },
        format="json",
    )
    assert attendee_response.status_code == 201, attendee_response.content
    organizer_response = guest.post(
        f"{_BASE}/organizers/register/",
        {
            "username": "flow_organizer",
            "email": "flow_organizer@example.com",
            "password": PASSWORD,
            "phone_number": 251911180011,
            "name": "Flow Hall",
        },
        format="json",
    )
    assert organizer_response.status_code == 201, organizer_response.content
    organizer_id = organizer_response.json()["result"]["id"]
    assert organizer_response.json()["result"]["status"] == "pending"

    approved = _auth(admin).post(f"{_BASE}/organizers/{organizer_id}/approve/")
    assert approved.status_code == 200, approved.content
    assert approved.json()["result"]["status"] == "approved"

    organizer = User.objects.get(email="flow_organizer@example.com")
    attendee = User.objects.get(email="flow_attendee@example.com")
    organizer_me = _auth(organizer).get("/api/v1/authentication/me/")
    attendee_me = _auth(attendee).get("/api/v1/authentication/me/")
    assert organizer_me.status_code == 200
    assert organizer_me.json()["result"]["user"]["organizer_status"] == "approved"
    assert attendee_me.json()["result"]["user"]["organizer_status"] is None

    settings_response = _auth(admin).patch(
        f"{_BASE}/platform-settings/update/",
        {"fee_rate_bps": 250},
        format="json",
    )
    assert settings_response.status_code == 200, settings_response.content
    assert settings_response.json()["result"]["fee_rate_bps"] == 250

    starts = timezone.now() + timedelta(days=10)
    ends = starts + timedelta(hours=3)
    organizer_client = _auth(organizer)
    event_response = organizer_client.post(
        f"{_BASE}/events/create/",
        {
            "title": "Flow Concert",
            "description": "Live band",
            "category": "concert",
            "venue": "Main Hall",
            "starts_at": starts.isoformat(),
            "ends_at": ends.isoformat(),
        },
        format="json",
    )
    assert event_response.status_code == 201, event_response.content
    event_id = event_response.json()["result"]["id"]

    ticket_type_response = organizer_client.post(
        f"{_BASE}/ticket-types/create/",
        {
            "event_id": event_id,
            "name": "Regular",
            "price": "500.00",
            "total_quantity": 10,
            "sale_starts_at": (timezone.now() - timedelta(days=1)).isoformat(),
            "sale_ends_at": ends.isoformat(),
            "max_per_purchase": 4,
        },
        format="json",
    )
    assert ticket_type_response.status_code == 201, ticket_type_response.content
    assert ticket_type_response.json()["result"]["price"] == "500.00"
    ticket_type_id = ticket_type_response.json()["result"]["id"]

    published = organizer_client.post(f"{_BASE}/events/{event_id}/publish/")
    assert published.status_code == 200, published.content
    assert published.json()["result"]["status"] == "published"

    attendee_client = _auth(attendee)
    listed = attendee_client.get(f"{_BASE}/events/")
    assert listed.status_code == 200, listed.content
    titles = [row["title"] for row in listed.json()["result"]["results"]]
    assert "Flow Concert" in titles

    booking = attendee_client.post(
        f"{_BASE}/bookings/create/",
        {"event_id": event_id, "items": [{"ticket_type_id": ticket_type_id, "quantity": 1}]},
        format="json",
        HTTP_IDEMPOTENCY_KEY="flow-booking-1",
    )
    assert booking.status_code == 201, booking.content
    booking_body = booking.json()["result"]
    assert booking_body["gross"] == "500.00"
    assert booking_body["platform_fee"] == "12.50"
    booking_id = booking_body["id"]

    replay = attendee_client.post(
        f"{_BASE}/bookings/create/",
        {"event_id": event_id, "items": [{"ticket_type_id": ticket_type_id, "quantity": 1}]},
        format="json",
        HTTP_IDEMPOTENCY_KEY="flow-booking-1",
    )
    assert replay.status_code == 201
    assert replay.json()["result"]["id"] == booking_id

    payment = attendee_client.post(f"{_BASE}/bookings/{booking_id}/payments/")
    assert payment.status_code == 201, payment.content
    payment_id = payment.json()["result"]["id"]
    simulated = attendee_client.post(
        f"{_BASE}/payments/{payment_id}/simulate/",
        {"outcome": "succeeded"},
        format="json",
    )
    assert simulated.status_code == 200, simulated.content
    assert simulated.json()["result"]["status"] == "succeeded"
    assert simulated.json()["result"]["amount"] == "500.00"

    balance = organizer_client.get(f"{_BASE}/balance/")
    assert balance.status_code == 200, balance.content
    assert balance.json()["result"]["available"] == "487.50"

    scanner_response = organizer_client.post(
        f"{_BASE}/scanner-accounts/create/",
        {
            "username": "flow_scanner",
            "email": "flow_scanner@example.com",
            "password": PASSWORD,
            "phone_number": 251911180013,
        },
        format="json",
    )
    assert scanner_response.status_code == 201, scanner_response.content
    scanner_id = scanner_response.json()["result"]["id"]
    assigned = organizer_client.post(
        f"{_BASE}/scanner-assignments/create/",
        {"event_id": event_id, "scanner_account_id": scanner_id},
        format="json",
    )
    assert assigned.status_code == 201, assigned.content

    tickets = attendee_client.get(f"{_BASE}/tickets/")
    assert tickets.status_code == 200, tickets.content
    code = tickets.json()["result"]["results"][0]["qr_token"]
    scanner = User.objects.get(email="flow_scanner@example.com")
    scanner_client = _auth(scanner)
    checked = scanner_client.post(f"{_BASE}/tickets/validate/", {"code": code}, format="json")
    assert checked.status_code == 200, checked.content
    again = scanner_client.post(f"{_BASE}/tickets/validate/", {"code": code}, format="json")
    assert again.status_code == 409

    account = organizer_client.post(
        f"{_BASE}/payout-accounts/create/",
        {"holder_name": "Flow Hall", "provider": "Bank", "account_number": "100200"},
        format="json",
    )
    assert account.status_code == 201, account.content
    payout = organizer_client.post(
        f"{_BASE}/payouts/create/",
        {"payout_account_id": account.json()["result"]["id"], "amount": "487.50"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="flow-payout-1",
    )
    assert payout.status_code == 201, payout.content
    approved_payout = _auth(admin).post(f"{_BASE}/payouts/{payout.json()['result']['id']}/approve/", {}, format="json")
    assert approved_payout.status_code == 200, approved_payout.content
    assert approved_payout.json()["result"]["status"] == "approved"

    cleared = organizer_client.get(f"{_BASE}/balance/")
    assert cleared.status_code == 200, cleared.content
    assert cleared.json()["result"]["available"] == "0.00"
    assert cleared.json()["result"]["ledger"] == "0.00"

    forbidden = attendee_client.post(
        f"{_BASE}/events/create/",
        {
            "title": "Nope",
            "description": "Not allowed",
            "category": "concert",
            "venue": "Hall",
            "starts_at": starts.isoformat(),
            "ends_at": ends.isoformat(),
        },
        format="json",
    )
    assert forbidden.status_code == 403
