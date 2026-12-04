from django.core.exceptions import ValidationError

from core.users.models import User


def login_user_create(
    *,
    username: str,
    email: str,
    password: str,
    phone_number: int | None = None,
) -> User:
    """Create a login with a lowercase email and a usable password."""
    if not password:
        raise ValidationError({"password": "A password is required."})
    extra: dict[str, int] = {}
    if phone_number is not None:
        extra["phone_number"] = phone_number
    return User.objects.create_user(
        username,
        email.strip().lower(),
        password=password,
        must_change_password=False,
        **extra,
    )
