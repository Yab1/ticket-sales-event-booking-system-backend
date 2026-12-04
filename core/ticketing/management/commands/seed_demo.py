from django.core.management.base import BaseCommand

from core.ticketing.demo import DEMO_ACCOUNTS, DEMO_PASSWORD
from core.ticketing.services.demo import seed_demo


class Command(BaseCommand):
    help = "Load demo roles, ten Ethiopian published events with covers, and one paid ticket."

    def handle(self, *args, **options):
        state = seed_demo()
        if state == "already":
            self.stdout.write("Demo data is already loaded.")
        else:
            self.stdout.write(self.style.SUCCESS("Demo data loaded."))
        self.stdout.write(f"Password for every demo account: {DEMO_PASSWORD}")
        for role, username, email, phone in DEMO_ACCOUNTS:
            self.stdout.write(f"  {role}: {email} ({username}, {phone})")
