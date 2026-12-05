from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from core.ticketing.models import Organizer
from core.users.constants import PASSWORD_MAX_LENGTH


@extend_schema_serializer(component_name="AttendeeRegisterInput")
class AttendeeRegisterInputSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=PASSWORD_MAX_LENGTH)
    phone_number = serializers.IntegerField(required=False, allow_null=True)


@extend_schema_serializer(component_name="OrganizerRegisterInput")
class OrganizerRegisterInputSerializer(AttendeeRegisterInputSerializer):
    name = serializers.CharField(max_length=255)


@extend_schema_serializer(component_name="RegisteredUserOutput")
class RegisteredUserOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    username = serializers.CharField()
    email = serializers.EmailField()
    phone_number = serializers.IntegerField(allow_null=True)


@extend_schema_serializer(component_name="OrganizerOutput")
class OrganizerOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    reference_id = serializers.CharField()
    user_id = serializers.UUIDField()
    name = serializers.CharField()
    status = serializers.CharField()
    rejection_note = serializers.CharField()
    created_at = serializers.DateTimeField()


@extend_schema_serializer(component_name="OrganizerUpdateInput")
class OrganizerUpdateInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)


@extend_schema_serializer(component_name="OrganizerRejectInput")
class OrganizerRejectInputSerializer(serializers.Serializer):
    rejection_note = serializers.CharField()


class OrganizerListQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Organizer.Status.choices, required=False)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100)
    offset = serializers.IntegerField(required=False, min_value=0)


@extend_schema_serializer(component_name="ProfileUpdateInput")
class ProfileUpdateInputSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    phone_number = serializers.IntegerField(required=False, allow_null=True)


@extend_schema_serializer(component_name="StaffAccountOutput")
class StaffAccountOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    user_id = serializers.UUIDField()
    organizer_id = serializers.UUIDField()
    organizer_name = serializers.CharField(source="organizer.name")
    organizer_reference_id = serializers.CharField(source="organizer.reference_id")
    username = serializers.CharField(source="user.username")
    email = serializers.EmailField(source="user.email")
    is_active = serializers.BooleanField(source="user.is_active")


@extend_schema_serializer(component_name="StaffAccountCreateInput")
class StaffAccountCreateInputSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=PASSWORD_MAX_LENGTH)
    phone_number = serializers.IntegerField(required=False, allow_null=True)
    organizer_id = serializers.UUIDField(
        required=False,
        allow_null=True,
        help_text="Required when an administrator creates staff for a host.",
    )


@extend_schema_serializer(component_name="StaffAccountActiveInput")
class StaffAccountActiveInputSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


@extend_schema_serializer(component_name="PosAssignmentInput")
class PosAssignmentInputSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    pos_account_id = serializers.UUIDField()


@extend_schema_serializer(component_name="ScannerAssignmentInput")
class ScannerAssignmentInputSerializer(serializers.Serializer):
    event_id = serializers.UUIDField()
    scanner_account_id = serializers.UUIDField()


@extend_schema_serializer(component_name="AssignmentOutput")
class AssignmentOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    event_id = serializers.UUIDField()
    created_at = serializers.DateTimeField()
