from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.ticketing.services.expiry import expire_pending_bookings


class Command(BaseCommand):
    help = "Cancel unpaid bookings whose hold has expired and release their tickets."

    def handle(self, *args, **options):
        try:
            count = expire_pending_bookings()
        except ValidationError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Expired {count} booking(s)."))
