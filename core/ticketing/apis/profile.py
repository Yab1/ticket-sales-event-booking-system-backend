from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response

from core.api.schema import OPENAPI_VALIDATION_ERRORS
from core.api.serializers import build_success_response_serializer
from core.api.views import AuthorizedAPIView
from core.authentication.serializers import MeUserOutputSerializer
from core.ticketing.constants import OPENAPI_TAG_TICKETING
from core.ticketing.serializers.people import ProfileUpdateInputSerializer
from core.ticketing.services.cache import bust_ticketing_cache
from core.ticketing.services.profile import profile_update


class ProfileUpdateApi(AuthorizedAPIView):
    authorization_resource_code = "Profile"
    authorization_action = "ticketing:profile:update"

    InputSerializer = ProfileUpdateInputSerializer
    OutputSerializer = MeUserOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="ProfileUpdateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_profile_update",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Update own email or phone",
    )
    def patch(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        user = profile_update(
            user=request.user,
            email=data.get("email"),
            phone_number=data.get("phone_number"),
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(user).data, status=status.HTTP_200_OK)
