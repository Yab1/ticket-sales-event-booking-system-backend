from django.db import transaction

from core.ticketing.services.login_user import login_user_create
from core.ticketing.services.roles import assign_product_role
from core.users.models import User


@transaction.atomic
def attendee_register(
    *,
    username: str,
    email: str,
    password: str,
    phone_number: int | None = None,
) -> User:
    user = login_user_create(
        username=username,
        email=email,
        password=password,
        phone_number=phone_number,
    )
    assign_product_role(user=user, role_code="attendee", assigned_by=None)
    return user
