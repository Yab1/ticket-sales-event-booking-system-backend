from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response

from core.api.schema import OPENAPI_VALIDATION_ERRORS
from core.api.serializers import build_success_response_serializer
from core.api.utils import cache_api_response
from core.api.views import AuthorizedAPIView
from core.ticketing.constants import CACHE_NAMESPACE, OPENAPI_TAG_TICKETING
from core.ticketing.selectors.dashboard import dashboard_for_user
from core.ticketing.serializers.finance import (
    DashboardOutputSerializer,
    PlatformSettingsOutputSerializer,
    PlatformSettingsUpdateInputSerializer,
)
from core.ticketing.services.platform_settings import platform_settings_state, platform_settings_update


class PlatformSettingsApi(AuthorizedAPIView):
    authorization_resource_code = "PlatformSettings"
    authorization_action = "ticketing:platform_settings:get"

    OutputSerializer = PlatformSettingsOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PlatformSettingsSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_platform_settings_get",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="Get the platform fee",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        return Response(self.OutputSerializer(platform_settings_state()).data, status=status.HTTP_200_OK)


class PlatformSettingsUpdateApi(AuthorizedAPIView):
    authorization_resource_code = "PlatformSettings"
    authorization_action = "ticketing:platform_settings:update"

    InputSerializer = PlatformSettingsUpdateInputSerializer
    OutputSerializer = PlatformSettingsOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PlatformSettingsUpdateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_platform_settings_update",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Set the platform fee",
    )
    def patch(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        state = platform_settings_update(
            fee_rate_bps=serializer.validated_data["fee_rate_bps"],
            updated_by=request.user,
        )
        return Response(self.OutputSerializer(state).data, status=status.HTTP_200_OK)


class DashboardApi(AuthorizedAPIView):
    authorization_resource_code = "Dashboard"
    authorization_action = "ticketing:dashboard:get"

    OutputSerializer = DashboardOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="DashboardSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_dashboard",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="Role dashboard counts",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        return Response(self.OutputSerializer(dashboard_for_user(user=request.user)).data, status=status.HTTP_200_OK)
