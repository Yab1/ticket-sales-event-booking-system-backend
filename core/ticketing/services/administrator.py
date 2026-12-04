from django.core.exceptions import ValidationError

from core.ticketing.services.login_user import login_user_create
from core.ticketing.services.roles import assign_product_role
from core.users.models import User


def administrator_create(*, username: str, email: str, password: str, phone_number: int) -> User:
    """Create a staff administrator and grant the administrator role.

    ``createsuperuser`` asks for a phone and does not grant a product role.
    """
    if User.objects.filter(email__iexact=email.strip()).exists():
        raise ValidationError({"email": "That email is already registered."})
    user = login_user_create(
        username=username,
        email=email,
        password=password,
        phone_number=phone_number,
    )
    user.is_staff = True
    user.is_superuser = True
    user.save(update_fields=["is_staff", "is_superuser", "updated_at"])
    assign_product_role(user=user, role_code="administrator", assigned_by=None)
    return user
