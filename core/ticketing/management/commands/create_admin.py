from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.ticketing.services.administrator import administrator_create


class Command(BaseCommand):
    help = "Create an administrator who can sign in to the API and Django admin."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--email", required=True)
        parser.add_argument("--password", required=True)
        parser.add_argument("--phone", required=True, type=int)

    def handle(self, *args, **options):
        try:
            user = administrator_create(
                username=options["username"],
                email=options["email"],
                password=options["password"],
                phone_number=options["phone"],
            )
        except ValidationError as exc:
            raise CommandError(exc.messages[0] if getattr(exc, "messages", None) else str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Administrator {user.email} is ready."))
