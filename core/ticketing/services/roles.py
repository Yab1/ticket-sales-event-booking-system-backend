from django.core.exceptions import ValidationError

from core.security.models import Role, UserRole
from core.security.services.permission import permission_sync_from_registry
from core.security.services.role import role_create, role_update
from core.security.services.user_role import user_role_assign
from core.ticketing.permissions import (
    ADMINISTRATOR_CODES,
    ATTENDEE_CODES,
    ORGANIZER_CODES,
    POS_CODES,
    SCANNER_CODES,
)
from core.users.models import User

PRODUCT_ROLE_CODES = ("administrator", "organizer", "attendee", "pos", "scanner")

_ROLE_DEFINITIONS = (
    ("administrator", "Administrator", ADMINISTRATOR_CODES),
    ("organizer", "Organizer", ORGANIZER_CODES),
    ("attendee", "Attendee", ATTENDEE_CODES),
    ("pos", "Point of sale", POS_CODES),
    ("scanner", "Scanner", SCANNER_CODES),
)


def ensure_ticketing_roles() -> dict[str, Role]:
    """Create or update the five product roles from the permission catalog."""
    permission_sync_from_registry()
    roles: dict[str, Role] = {}
    for code, name, codes in _ROLE_DEFINITIONS:
        wanted = list(dict.fromkeys(codes))
        role = Role.objects.filter(code=code).first()
        if role is None:
            role = role_create(code=code, name=name, description=name, permission_codes=wanted)
        else:
            existing = set(role.permissions.values_list("code", flat=True))
            if existing != set(wanted) or role.name != name:
                role_update(role_id=role.id, data={"name": name, "permission_codes": wanted})
                role.refresh_from_db()
        roles[code] = role
    return roles


def assign_product_role(*, user: User, role_code: str, assigned_by: User | None) -> UserRole:
    """Give a new account its one product role. A second role is refused."""
    if role_code not in PRODUCT_ROLE_CODES:
        raise ValidationError({"role": "Unknown account role."})
    ensure_ticketing_roles()
    already = UserRole.objects.filter(user=user, role__code__in=PRODUCT_ROLE_CODES).exists()
    if already:
        raise ValidationError({"role": "This account already has a role."})
    role = Role.objects.get(code=role_code)
    return user_role_assign(user=user, role=role, assigned_by=assigned_by)
