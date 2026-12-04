from django.core.exceptions import ValidationError

from core.users.models import User


def profile_update(*, user: User, email: str | None = None, phone_number: int | None = None) -> User:
    if email is None and phone_number is None:
        raise ValidationError({"email": "Provide an email or a phone number."})
    if email is not None:
        user.email = email
    if phone_number is not None:
        user.phone_number = phone_number
    user.full_clean()
    user.save()
    return user
