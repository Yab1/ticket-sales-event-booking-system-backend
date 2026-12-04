import pytest

from core.common.services import model_update
from core.ticketing.models import Organizer
from core.users.models import User


def _organizer(*, username: str, email: str, phone: int, name: str) -> Organizer:
    user = User.objects.create_user(username, email, password="NotAWeakPassw0rd!", phone_number=phone)
    row = Organizer(user=user, name=name, created_by=user, updated_by=user)
    row.full_clean()
    row.save()
    return row


@pytest.mark.django_db
class ModelUpdateTests:
    def test_updates_only_listed_fields_present_in_data(self):
        organizer = _organizer(username="mu_a", email="mu_a@example.com", phone=251911000301, name="Original")

        updated, has_updated = model_update(
            instance=organizer,
            fields=["name"],
            data={"name": "Changed", "metadata": {"ignored": True}},
        )

        assert has_updated is True
        assert updated.name == "Changed"
        organizer.refresh_from_db()
        assert organizer.name == "Changed"

    def test_skips_when_value_unchanged(self):
        organizer = _organizer(username="mu_b", email="mu_b@example.com", phone=251911000302, name="Same")
        before = organizer.updated_at

        updated, has_updated = model_update(
            instance=organizer,
            fields=["name"],
            data={"name": "Same"},
        )

        assert has_updated is False
        assert updated.updated_at == before

    def test_rejects_unknown_field_name(self):
        organizer = _organizer(username="mu_c", email="mu_c@example.com", phone=251911000303, name="X")

        with pytest.raises(AssertionError):
            model_update(
                instance=organizer,
                fields=["not_a_field"],
                data={"not_a_field": "nope"},
            )
