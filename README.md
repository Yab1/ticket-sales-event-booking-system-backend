# Ticket Sales and Event Booking System

Django and Django REST Framework backend for online ticket sales, point-of-sale cash sales, QR check-in, and organizer payouts. Money is stored as integer minor units (ETB, 1 santim = 0.01 ETB). The API returns money as a two-decimal string such as `"500.00"`.

The React frontend is a separate project. This repository is the API, the database, and the Docker stack a reviewer can start without installing Django or PostgreSQL.

## Run with Docker Compose

```bash
cp .env.example .env
# Set DJANGO_SECRET_KEY and DJANGO_DB_PASSWORD.
docker compose up --build
```

The API listens on `http://localhost:8000`. On startup the `api` service applies migrations and loads the demo accounts. Event cover images are stored on the `media_data` volume and served from `/media/` while `DJANGO_DEBUG` is true.

API docs (staff session): `http://localhost:8000/docs/`. Health probes: `/live/`, `/ready/`, `/health/`.

Create another administrator from the running stack:

```bash
docker compose exec api python manage.py create_admin \
  --username admin2 \
  --email admin2@example.com \
  --password 'NotAWeakPassw0rd!' \
  --phone 251911190099
```

Reload the sample event and accounts (a second run does nothing if they already exist):

```bash
docker compose exec api python manage.py seed_demo
```

Release every unpaid hold that has already expired:

```bash
docker compose exec api python manage.py expire_pending_bookings
```

### Tests

```bash
docker compose exec api python -m pytest --no-cov
```

From a machine that already has [uv](https://docs.astral.sh/uv/) and a Postgres the tests can reach:

```bash
uv run --extra dev python -m pytest --no-cov
```

Tests use PostgreSQL. Concurrency tests take real row locks.

## Demo accounts

Every demo account uses the password `NotAWeakPassw0rd!` and does not need a password change on first login.

| Role | Email | Phone |
|---|---|---|
| Administrator | admin@demo.test | 251911190001 |
| Organizer | organizer@demo.test | 251911190002 |
| Attendee | attendee@demo.test | 251911190003 |
| Point of sale | pos@demo.test | 251911190004 |
| Scanner | scanner@demo.test | 251911190005 |

The seed also publishes **Addis Jazz Night** (Regular ticket `"500.00"`, fee 2.50%), assigns the POS and scanner accounts to that event, registers a payout account for Demo Hall, and leaves the attendee with one paid ticket. Sign in with `POST /api/v1/authentication/token/` using `email` and `password`.

## Employer paths

The brief lists `/api/...` paths. This API uses the project's `/api/v1/` style. The behavior is the same.

| Brief | This API |
|---|---|
| `POST /api/auth/register/` | `POST /api/v1/ticketing/attendees/register/` |
| `POST /api/auth/login/` | `POST /api/v1/authentication/token/` |
| `GET /api/auth/me/` | `GET /api/v1/authentication/me/` |
| `GET /api/events/` | `GET /api/v1/ticketing/events/` |
| `POST /api/events/` | `POST /api/v1/ticketing/events/create/` |
| `GET /api/events/{id}/` | `GET /api/v1/ticketing/events/{id}/` |
| `PATCH /api/events/{id}/` | `PATCH /api/v1/ticketing/events/{id}/update/` |
| `POST /api/events/{id}/publish/` | `POST /api/v1/ticketing/events/{id}/publish/` |
| `POST /api/events/{id}/cancel/` | `POST /api/v1/ticketing/events/{id}/cancel/` |
| `GET /api/events/{id}/ticket-types/` | `GET /api/v1/ticketing/ticket-types/?event_id={id}` |
| `POST /api/bookings/` | `POST /api/v1/ticketing/bookings/create/` |
| `GET /api/bookings/` | `GET /api/v1/ticketing/bookings/` |
| `GET /api/bookings/{id}/` | `GET /api/v1/ticketing/bookings/{id}/` |
| `POST /api/bookings/{id}/payments/` | `POST /api/v1/ticketing/bookings/{id}/payments/` |
| `POST /api/payments/{id}/simulate/` | `POST /api/v1/ticketing/payments/{id}/simulate/` |
| `POST /api/pos/sales/` | `POST /api/v1/ticketing/pos-sales/create/` |
| `GET /api/pos/sales/` | `GET /api/v1/ticketing/pos-sales/` |
| `GET /api/tickets/` | `GET /api/v1/ticketing/tickets/` |
| `POST /api/tickets/validate/` | `POST /api/v1/ticketing/tickets/validate/` |
| `GET /api/organizer/balance/` | `GET /api/v1/ticketing/balance/` |
| `GET /api/organizer/payouts/` | `GET /api/v1/ticketing/payouts/` |
| `POST /api/organizer/payouts/` | `POST /api/v1/ticketing/payouts/create/` |
| `GET /api/admin/payouts/` | `GET /api/v1/ticketing/payouts/` (administrator sees every request) |
| `POST /api/admin/payouts/{id}/approve/` | `POST /api/v1/ticketing/payouts/{id}/approve/` |
| `POST /api/admin/payouts/{id}/reject/` | `POST /api/v1/ticketing/payouts/{id}/reject/` |
| `GET /api/dashboard/` | `GET /api/v1/ticketing/dashboard/` |

Booking create, POS sale, and payout request require an `Idempotency-Key` header. The same key and body replay the stored response. The same key and a different body returns 409.

Profile edits are `PATCH /api/v1/ticketing/profile/`. Organizer registration is `POST /api/v1/ticketing/organizers/register/` and stays pending until an administrator approves it. `GET /api/v1/authentication/me/` includes `organizer_status`.

Successful responses are wrapped as `{ "status", "result", "meta", "message" }`. The payload is in `result`.

## Data

One organizer profile, then events, ticket types, and assignments. A booking belongs to an event. Online bookings have an attendee and an expiry. POS bookings have a POS account, no attendee, and no expiry. A booking has line items, at most one payment, and one ticket per seat. A ticket has at most one check-in. The ledger (`FinancialTransaction`) is append-only. A payout request points at a payout account and, once approved, at one negative ledger row.

Reference ids look like `TS-EVT-XXXXXX`, `TS-BKG-`, `TS-TKT-`, `TS-ORG-`, and `TS-POR-`.

### Lock order

When one write touches more than one of these rows, it locks **payment, then booking, then ticket types ordered by id**. A sale does not lock the event or the organizer. Cancelling an event locks the event first, then follows that same order, and retries if the pending set changes. A payout request locks the organizer only. Approval locks the organizer, then the payout request.

Inventory counters change with row locks and `F()` updates. Sold plus reserved cannot pass the total.

### Fee

The platform fee is one percentage, stored as basis points on the single `PlatformSettings` row. 250 means 2.50%.

```text
platform_fee_minor = floor(gross_minor * fee_rate_bps / 10000)
```

The rate and the fee are copied onto the booking. A successful sale writes a positive `sale_credit` for the gross and, when the fee is not zero, a negative `platform_fee`. The ledger sum is the organizer's net. There is no fee row when the fee is zero. If the settings row is missing, the fee is zero.

Available balance is the ledger sum minus pending payout amounts. Approving a payout checks the balance again and does not count the request being approved, so a request for the full available balance can succeed. Approval writes exactly one negative `payout` row.

### Rules that are easy to miss

- Free tickets are out of scope. Price, gross, and payment amount are at least 1 santim.
- A cancelled event releases pending online holds and voids unused tickets. Confirmed sales are not refunded. The ledger keeps that revenue.
- A failed simulated payment is not retried. The attendee starts a new booking.
- An organizer has at most one pending payout. Rejection writes no ledger row.
- An organizer receives the organizer role only when an administrator approves the profile.
- Online payment is simulated. No card is charged.
- POS sales are cash. They are confirmed immediately and are not stored as simulated online payments.
- Check-in accepts the ticket `qr_token` (exact) or `reference_id` (case-insensitive). A second check-in returns 409.

## Local development without the app container

Postgres and Redis can still be started from `infra/` for day-to-day work:

```bash
cp .env.example .env
cp infra/.env.example infra/.env
make infra-up-core
uv run python manage.py migrate
uv run python manage.py seed_demo
uv run python manage.py runserver
```

Point `DJANGO_DB_HOST` at that Postgres. Cover images are files under `media/`.

## Known limitations

- Confirmed sales are not refunded or voided per booking (event cancel voids unused tickets only).
- Online payment is simulated; there is no real payment gateway or email delivery.
- Password reset depends on mail settings; demo accounts do not require a first-login password change.
- The React frontend lives in a separate repository. Start it with its own `docker compose up --build` (or `yarn dev`) after this API is up on port 8000.
