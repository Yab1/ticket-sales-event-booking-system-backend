from typing import Any, cast
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response

from core.api.pagination import LimitOffsetPagination, get_paginated_response
from core.api.schema import OPENAPI_VALIDATION_ERRORS
from core.api.serializers import build_paginated_result_serializer, build_success_response_serializer
from core.api.utils import cache_api_response
from core.api.views import AuthorizedAPIView
from core.ticketing.constants import CACHE_NAMESPACE, OPENAPI_TAG_TICKETING
from core.ticketing.selectors.catalog import pos_account_list, scanner_account_list
from core.ticketing.serializers.people import (
    AssignmentOutputSerializer,
    PosAssignmentInputSerializer,
    ScannerAssignmentInputSerializer,
    StaffAccountActiveInputSerializer,
    StaffAccountCreateInputSerializer,
    StaffAccountOutputSerializer,
)
from core.ticketing.services import (
    event_pos_assign,
    event_scanner_assign,
    pos_account_create,
    pos_account_set_active,
    scanner_account_create,
    scanner_account_set_active,
)
from core.ticketing.services.cache import bust_ticketing_cache


class _Pages(LimitOffsetPagination):
    default_limit = 25
    max_limit = 100


class PosAccountCreateApi(AuthorizedAPIView):
    authorization_resource_code = "PosAccount"
    authorization_action = "ticketing:pos_account:create"

    InputSerializer = StaffAccountCreateInputSerializer
    OutputSerializer = StaffAccountOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PosAccountCreateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_pos_account_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={201: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Create a point-of-sale account",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        account = pos_account_create(
            organizer_user=request.user,
            username=data["username"],
            email=data["email"],
            password=data["password"],
            phone_number=data.get("phone_number"),
            organizer_id=data.get("organizer_id"),
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(account).data, status=status.HTTP_201_CREATED)


class PosAccountListApi(AuthorizedAPIView):
    authorization_resource_code = "PosAccount"
    authorization_action = "ticketing:pos_account:list"

    Pagination = _Pages
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="PosAccountListPaginatedResult",
        item_serializer=StaffAccountOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PosAccountListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_pos_account_list",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List point-of-sale accounts",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=StaffAccountOutputSerializer,
            queryset=pos_account_list(user=request.user),
            request=request,
            view=self,
        )


class PosAccountUpdateApi(AuthorizedAPIView):
    authorization_resource_code = "PosAccount"
    authorization_action = "ticketing:pos_account:update"

    InputSerializer = StaffAccountActiveInputSerializer
    OutputSerializer = StaffAccountOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PosAccountUpdateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_pos_account_update",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Activate or deactivate a point-of-sale account",
    )
    def patch(self, request, id: UUID) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account = pos_account_set_active(
            pos_account_id=id,
            organizer_user=request.user,
            is_active=serializer.validated_data["is_active"],
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(account).data, status=status.HTTP_200_OK)


class ScannerAccountCreateApi(AuthorizedAPIView):
    authorization_resource_code = "ScannerAccount"
    authorization_action = "ticketing:scanner_account:create"

    InputSerializer = StaffAccountCreateInputSerializer
    OutputSerializer = StaffAccountOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="ScannerAccountCreateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_scanner_account_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={201: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Create a scanner account",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        account = scanner_account_create(
            organizer_user=request.user,
            username=data["username"],
            email=data["email"],
            password=data["password"],
            phone_number=data.get("phone_number"),
            organizer_id=data.get("organizer_id"),
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(account).data, status=status.HTTP_201_CREATED)


class ScannerAccountListApi(AuthorizedAPIView):
    authorization_resource_code = "ScannerAccount"
    authorization_action = "ticketing:scanner_account:list"

    Pagination = _Pages
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="ScannerAccountListPaginatedResult",
        item_serializer=StaffAccountOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="ScannerAccountListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_scanner_account_list",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List scanner accounts",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=StaffAccountOutputSerializer,
            queryset=scanner_account_list(user=request.user),
            request=request,
            view=self,
        )


class ScannerAccountUpdateApi(AuthorizedAPIView):
    authorization_resource_code = "ScannerAccount"
    authorization_action = "ticketing:scanner_account:update"

    InputSerializer = StaffAccountActiveInputSerializer
    OutputSerializer = StaffAccountOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="ScannerAccountUpdateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_scanner_account_update",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Activate or deactivate a scanner account",
    )
    def patch(self, request, id: UUID) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account = scanner_account_set_active(
            scanner_account_id=id,
            organizer_user=request.user,
            is_active=serializer.validated_data["is_active"],
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(account).data, status=status.HTTP_200_OK)


class PosAssignmentApi(AuthorizedAPIView):
    authorization_resource_code = "Assignment"
    authorization_action = "ticketing:assignment:update"

    InputSerializer = PosAssignmentInputSerializer
    OutputSerializer = AssignmentOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PosAssignmentSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_pos_assignment_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={201: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Assign a point-of-sale account to an event",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        row = event_pos_assign(
            organizer_user=request.user,
            event_id=data["event_id"],
            pos_account_id=data["pos_account_id"],
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(row).data, status=status.HTTP_201_CREATED)


class ScannerAssignmentApi(AuthorizedAPIView):
    authorization_resource_code = "Assignment"
    authorization_action = "ticketing:assignment:update"

    InputSerializer = ScannerAssignmentInputSerializer
    OutputSerializer = AssignmentOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="ScannerAssignmentSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_scanner_assignment_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={201: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Assign a scanner account to an event",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        row = event_scanner_assign(
            organizer_user=request.user,
            event_id=data["event_id"],
            scanner_account_id=data["scanner_account_id"],
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(row).data, status=status.HTTP_201_CREATED)
