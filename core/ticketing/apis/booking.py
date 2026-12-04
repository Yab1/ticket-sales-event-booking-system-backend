from typing import Any, cast
from uuid import UUID

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response

from core.api.pagination import LimitOffsetPagination, get_paginated_response
from core.api.schema import OPENAPI_ERRORS
from core.api.serializers import build_paginated_result_serializer, build_success_response_serializer
from core.api.utils import cache_api_response, idempotent
from core.api.views import AuthorizedAPIView
from core.ticketing.constants import CACHE_NAMESPACE, OPENAPI_TAG_TICKETING
from core.ticketing.selectors.catalog import booking_get, booking_list
from core.ticketing.serializers.sales import (
    BookingCreateInputSerializer,
    BookingListQuerySerializer,
    BookingOutputSerializer,
)
from core.ticketing.services import booking_create
from core.ticketing.services.cache import bust_ticketing_cache


class _Pages(LimitOffsetPagination):
    default_limit = 25
    max_limit = 100


class BookingCreateApi(AuthorizedAPIView):
    authorization_resource_code = "Booking"
    authorization_action = "ticketing:booking:create"

    InputSerializer = BookingCreateInputSerializer
    OutputSerializer = BookingOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="BookingCreateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_booking_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        parameters=[
            OpenApiParameter(name="Idempotency-Key", type=str, location=OpenApiParameter.HEADER, required=True),
        ],
        responses={201: SuccessResponseSerializer, **OPENAPI_ERRORS},
        summary="Create booking",
    )
    @idempotent(operation="ticketing_booking_create")
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        booking = booking_create(attendee=request.user, event_id=data["event_id"], items=data["items"])
        bust_ticketing_cache()
        booking = booking_get(booking_id=booking.id, user=request.user)
        return Response(self.OutputSerializer(booking).data, status=status.HTTP_201_CREATED)


class BookingListApi(AuthorizedAPIView):
    authorization_resource_code = "Booking"
    authorization_action_any = ("ticketing:booking:list_all", "ticketing:booking:list")

    Pagination = _Pages
    QuerySerializer = BookingListQuerySerializer
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="BookingListPaginatedResult",
        item_serializer=BookingOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="BookingListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_booking_list",
        tags=[OPENAPI_TAG_TICKETING],
        parameters=[QuerySerializer],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List bookings",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        query = self.QuerySerializer(data=request.query_params.dict())
        query.is_valid(raise_exception=True)
        queryset = booking_list(filters=cast(dict[str, Any], query.validated_data), user=request.user)
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=BookingOutputSerializer,
            queryset=queryset,
            request=request,
            view=self,
        )


class BookingGetApi(AuthorizedAPIView):
    authorization_resource_code = "Booking"
    authorization_action = "ticketing:booking:get"

    OutputSerializer = BookingOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="BookingGetSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_booking_get",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None, 404: None},
        summary="Get booking",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE, resource_id_kwarg="id")
    def get(self, request, id: UUID) -> Response:
        booking = booking_get(booking_id=id, user=request.user)
        return Response(self.OutputSerializer(booking).data, status=status.HTTP_200_OK)
