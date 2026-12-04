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
from core.ticketing.selectors.catalog import organizer_list
from core.ticketing.selectors.organizer import organizer_for_user
from core.ticketing.serializers.people import (
    OrganizerListQuerySerializer,
    OrganizerOutputSerializer,
    OrganizerRejectInputSerializer,
    OrganizerUpdateInputSerializer,
)
from core.ticketing.services import organizer_approve, organizer_reject, organizer_update
from core.ticketing.services.cache import bust_ticketing_cache


class _Pages(LimitOffsetPagination):
    default_limit = 25
    max_limit = 100


class OrganizerMeApi(AuthorizedAPIView):
    authorization_resource_code = "Organizer"
    authorization_action = "ticketing:organizer:get"

    OutputSerializer = OrganizerOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="OrganizerMeSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_organizer_me",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None, 404: None},
        summary="Get own organizer profile",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        profile = organizer_for_user(user=request.user)
        return Response(self.OutputSerializer(profile).data, status=status.HTTP_200_OK)


class OrganizerMeUpdateApi(AuthorizedAPIView):
    authorization_resource_code = "Organizer"
    authorization_action = "ticketing:organizer:update"

    InputSerializer = OrganizerUpdateInputSerializer
    OutputSerializer = OrganizerOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="OrganizerMeUpdateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_organizer_me_update",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Rename own organization",
    )
    def patch(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = organizer_update(organizer_user=request.user, name=serializer.validated_data["name"])
        bust_ticketing_cache()
        return Response(self.OutputSerializer(profile).data, status=status.HTTP_200_OK)


class OrganizerListApi(AuthorizedAPIView):
    authorization_resource_code = "Organizer"
    authorization_action = "ticketing:organizer:list"

    Pagination = _Pages
    QuerySerializer = OrganizerListQuerySerializer
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="OrganizerListPaginatedResult",
        item_serializer=OrganizerOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="OrganizerListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_organizer_list",
        tags=[OPENAPI_TAG_TICKETING],
        parameters=[QuerySerializer],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List organizers",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        query = self.QuerySerializer(data=request.query_params.dict())
        query.is_valid(raise_exception=True)
        queryset = organizer_list(filters=cast(dict[str, Any], query.validated_data))
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=OrganizerOutputSerializer,
            queryset=queryset,
            request=request,
            view=self,
        )


class OrganizerApproveApi(AuthorizedAPIView):
    authorization_resource_code = "Organizer"
    authorization_action = "ticketing:organizer:approve"

    OutputSerializer = OrganizerOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="OrganizerApproveSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_organizer_approve",
        tags=[OPENAPI_TAG_TICKETING],
        request=None,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Approve organizer",
    )
    def post(self, request, id: UUID) -> Response:
        profile = organizer_approve(organizer_id=id, reviewed_by=request.user)
        bust_ticketing_cache()
        return Response(self.OutputSerializer(profile).data, status=status.HTTP_200_OK)


class OrganizerRejectApi(AuthorizedAPIView):
    authorization_resource_code = "Organizer"
    authorization_action = "ticketing:organizer:reject"

    InputSerializer = OrganizerRejectInputSerializer
    OutputSerializer = OrganizerOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="OrganizerRejectSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_organizer_reject",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Reject organizer",
    )
    def post(self, request, id: UUID) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = organizer_reject(
            organizer_id=id,
            reviewed_by=request.user,
            rejection_note=serializer.validated_data["rejection_note"],
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(profile).data, status=status.HTTP_200_OK)
