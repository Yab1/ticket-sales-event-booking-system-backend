from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.api.schema import OPENAPI_VALIDATION_ERRORS
from core.api.serializers import build_success_response_serializer
from core.api.views import AuthorizedAPIView
from core.ticketing.constants import OPENAPI_TAG_TICKETING
from core.ticketing.serializers.people import (
    AttendeeRegisterInputSerializer,
    OrganizerOutputSerializer,
    OrganizerRegisterInputSerializer,
    RegisteredUserOutputSerializer,
)
from core.ticketing.services import attendee_register, organizer_register


class AttendeeRegisterApi(AuthorizedAPIView):
    permission_classes = [AllowAny]

    InputSerializer = AttendeeRegisterInputSerializer
    OutputSerializer = RegisteredUserOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="AttendeeRegisterSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_attendee_register",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={201: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Register an attendee",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        user = attendee_register(
            username=data["username"],
            email=data["email"],
            password=data["password"],
            phone_number=data.get("phone_number"),
        )
        return Response(self.OutputSerializer(user).data, status=status.HTTP_201_CREATED)


class OrganizerRegisterApi(AuthorizedAPIView):
    permission_classes = [AllowAny]

    InputSerializer = OrganizerRegisterInputSerializer
    OutputSerializer = OrganizerOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="OrganizerRegisterSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_organizer_register",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={201: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Register a pending organizer",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        profile = organizer_register(
            username=data["username"],
            email=data["email"],
            password=data["password"],
            name=data["name"],
            phone_number=data.get("phone_number"),
        )
        return Response(self.OutputSerializer(profile).data, status=status.HTTP_201_CREATED)
