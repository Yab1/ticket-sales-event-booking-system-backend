import pytest
from django.conf import settings
from django.core.exceptions import ValidationError

from core.security.models import UserRole
from core.security.services import role_create, role_update, user_role_assign, user_role_revoke
from core.security.testing import grant_permissions
from core.users.models import User


def _user(*, username: str, email: str, phone: int) -> User:
    return User.objects.create_user(
        username=username,
        email=email,
        password="NotAWeakPassw0rd!",
        phone_number=phone,
    )


@pytest.mark.django_db
class RoleServiceTests:
    def test_create_with_codes_and_assign(self):
        user = _user(username="sec_role_a", email="sec_role_a@example.com", phone=251911000311)
        role = role_create(
            code="event_author",
            name="Event author",
            permission_codes=["ticketing:event:create", "ticketing:event:list"],
        )
        prefix = settings.REFERENCE_ID_PLATFORM_PREFIX
        assert role.reference_id.startswith(f"{prefix}-ROL-")
        assert set(role.permissions.values_list("code", flat=True)) == {
            "ticketing:event:create",
            "ticketing:event:list",
        }
        user_role_assign(user=user, role=role)
        assert UserRole.objects.filter(user=user, role=role).count() == 1

    def test_unknown_code_rejected(self):
        with pytest.raises(ValidationError):
            role_create(code="bad", name="Bad", permission_codes=["not:a:real"])

    def test_update_replaces_permissions(self):
        role = role_create(
            code="swap",
            name="Swap",
            permission_codes=["ticketing:event:list"],
        )
        role_update(role_id=role.id, data={"permission_codes": ["ticketing:event:publish"]})
        assert list(role.permissions.values_list("code", flat=True)) == ["ticketing:event:publish"]

    def test_revoke_drops_perm(self):
        user = _user(username="sec_role_b", email="sec_role_b@example.com", phone=251911000312)
        grant_permissions(user=user, codes=["ticketing:event:list"])
        link = UserRole.objects.get(user=user)
        user_role_revoke(user_id=user.id, role_id=link.role_id)
        from core.security.services import user_has_permission

        assert user_has_permission(user=user, action="ticketing:event:list") is False
