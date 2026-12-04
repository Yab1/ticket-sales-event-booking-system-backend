from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response

from core.api.pagination import LimitOffsetPagination, get_paginated_response
from core.api.schema import OPENAPI_ERRORS
from core.api.serializers import build_paginated_result_serializer, build_success_response_serializer
from core.api.utils import cache_api_response
from core.api.views import AuthorizedAPIView
from core.ticketing.constants import CACHE_NAMESPACE, OPENAPI_TAG_TICKETING
from core.ticketing.selectors.catalog import check_in_list, ticket_list
from core.ticketing.serializers.sales import (
    TicketCheckInInputSerializer,
    TicketCheckInOutputSerializer,
    TicketListQuerySerializer,
    TicketOutputSerializer,
)
from core.ticketing.services import ticket_check_in
from core.ticketing.services.cache import bust_ticketing_cache


class _Pages(LimitOffsetPagination):
    default_limit = 25
    max_limit = 100


class TicketListApi(AuthorizedAPIView):
    authorization_resource_code = "Ticket"
    authorization_action = "ticketing:ticket:list"

    Pagination = _Pages
    QuerySerializer = TicketListQuerySerializer
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="TicketListPaginatedResult",
        item_serializer=TicketOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="TicketListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_ticket_list",
        tags=[OPENAPI_TAG_TICKETING],
        parameters=[QuerySerializer],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List tickets",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        query = self.QuerySerializer(data=request.query_params.dict())
        query.is_valid(raise_exception=True)
        queryset = ticket_list(filters=cast(dict[str, Any], query.validated_data), user=request.user)
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=TicketOutputSerializer,
            queryset=queryset,
            request=request,
            view=self,
        )


class TicketCheckInApi(AuthorizedAPIView):
    authorization_resource_code = "Ticket"
    authorization_action = "ticketing:ticket:validate"

    InputSerializer = TicketCheckInInputSerializer
    OutputSerializer = TicketCheckInOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="TicketCheckInSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_ticket_check_in",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_ERRORS},
        summary="Validate and check in a ticket",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        check_in = ticket_check_in(scanner_user=request.user, code=serializer.validated_data["code"])
        bust_ticketing_cache()
        return Response(self.OutputSerializer(check_in).data, status=status.HTTP_200_OK)


class CheckInListApi(AuthorizedAPIView):
    authorization_resource_code = "CheckIn"
    authorization_action = "ticketing:check_in:list"

    Pagination = _Pages
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="CheckInListPaginatedResult",
        item_serializer=TicketCheckInOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="CheckInListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_check_in_list",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List check-ins",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=TicketCheckInOutputSerializer,
            queryset=check_in_list(user=request.user),
            request=request,
            view=self,
        )
