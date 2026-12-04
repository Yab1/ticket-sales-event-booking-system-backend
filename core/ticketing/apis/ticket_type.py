from typing import Any, cast
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.api.pagination import LimitOffsetPagination, get_paginated_response
from core.api.schema import OPENAPI_VALIDATION_ERRORS
from core.api.serializers import build_paginated_result_serializer, build_success_response_serializer
from core.api.utils import cache_api_response
from core.api.views import AuthorizedAPIView
from core.ticketing.constants import CACHE_NAMESPACE, OPENAPI_TAG_TICKETING
from core.ticketing.selectors.catalog import ticket_type_list
from core.ticketing.selectors.ticket_type import ticket_type_for_organizer
from core.ticketing.serializers.catalog import (
    TicketTypeCreateInputSerializer,
    TicketTypeListQuerySerializer,
    TicketTypeOutputSerializer,
    TicketTypeUpdateInputSerializer,
)
from core.ticketing.services import ticket_type_create, ticket_type_update
from core.ticketing.services.cache import bust_ticketing_cache


class _Pages(LimitOffsetPagination):
    default_limit = 25
    max_limit = 100


def _price(data: dict[str, Any]) -> dict[str, Any]:
    if "price" in data:
        data["price_minor"] = data.pop("price")
    return data


class TicketTypeCreateApi(AuthorizedAPIView):
    authorization_resource_code = "TicketType"
    authorization_action = "ticketing:ticket_type:create"

    InputSerializer = TicketTypeCreateInputSerializer
    OutputSerializer = TicketTypeOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="TicketTypeCreateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_ticket_type_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={201: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Create ticket type",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = _price(cast(dict[str, Any], serializer.validated_data))
        ticket_type = ticket_type_create(
            event_id=data["event_id"],
            organizer_user=request.user,
            name=data["name"],
            price_minor=data["price_minor"],
            total_quantity=data["total_quantity"],
            sale_starts_at=data["sale_starts_at"],
            sale_ends_at=data["sale_ends_at"],
            max_per_purchase=data["max_per_purchase"],
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(ticket_type).data, status=status.HTTP_201_CREATED)


class TicketTypeListApi(AuthorizedAPIView):
    """Ticket types for published events are public for browsing and checkout prep."""

    permission_classes = [AllowAny]
    authorization_resource_code = "TicketType"

    Pagination = _Pages
    QuerySerializer = TicketTypeListQuerySerializer
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="TicketTypeListPaginatedResult",
        item_serializer=TicketTypeOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="TicketTypeListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_ticket_type_list",
        tags=[OPENAPI_TAG_TICKETING],
        parameters=[QuerySerializer],
        responses={200: SuccessResponseSerializer, 403: None, 404: None},
        summary="List ticket types",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        query = self.QuerySerializer(data=request.query_params.dict())
        query.is_valid(raise_exception=True)
        data = cast(dict[str, Any], query.validated_data)
        queryset = ticket_type_list(event_id=data["event_id"], user=request.user)
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=TicketTypeOutputSerializer,
            queryset=queryset,
            request=request,
            view=self,
        )


class TicketTypeUpdateApi(AuthorizedAPIView):
    authorization_resource_code = "TicketType"
    authorization_action = "ticketing:ticket_type:update"

    InputSerializer = TicketTypeUpdateInputSerializer
    OutputSerializer = TicketTypeOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="TicketTypeUpdateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_ticket_type_update",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Update ticket type",
    )
    def patch(self, request, id: UUID) -> Response:
        serializer = self.InputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        ticket_type = ticket_type_update(
            ticket_type_id=id,
            organizer_user=request.user,
            data=_price(cast(dict[str, Any], serializer.validated_data)),
        )
        bust_ticketing_cache()
        ticket_type = ticket_type_for_organizer(ticket_type_id=ticket_type.id, organizer_user=request.user)
        return Response(self.OutputSerializer(ticket_type).data, status=status.HTTP_200_OK)
