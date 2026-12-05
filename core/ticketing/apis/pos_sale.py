from collections import OrderedDict
from typing import Any, cast

from django.db.models import Sum
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.response import Response

from core.api.pagination import LimitOffsetPagination, get_paginated_response
from core.api.schema import OPENAPI_ERRORS
from core.api.serializers import build_success_response_serializer
from core.api.utils import cache_api_response, idempotent
from core.api.utils.serializers import create_serializer_class
from core.api.views import AuthorizedAPIView
from core.ticketing.constants import CACHE_NAMESPACE, OPENAPI_TAG_TICKETING
from core.ticketing.selectors.catalog import booking_get, pos_sale_list
from core.ticketing.serializers.sales import (
    BookingListQuerySerializer,
    BookingOutputSerializer,
    PosSaleCreateInputSerializer,
)
from core.ticketing.services import pos_sale_create
from core.ticketing.services.cache import bust_ticketing_cache


class _Pages(LimitOffsetPagination):
    default_limit = 25
    max_limit = 100


class PosSaleCreateApi(AuthorizedAPIView):
    authorization_resource_code = "PosSale"
    authorization_action = "ticketing:pos_sale:create"

    InputSerializer = PosSaleCreateInputSerializer
    OutputSerializer = BookingOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PosSaleCreateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_pos_sale_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        parameters=[
            OpenApiParameter(name="Idempotency-Key", type=str, location=OpenApiParameter.HEADER, required=True),
        ],
        responses={201: SuccessResponseSerializer, **OPENAPI_ERRORS},
        summary="Record a cash sale",
    )
    @idempotent(operation="ticketing_pos_sale_create")
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        booking = pos_sale_create(
            pos_user=request.user,
            event_id=data["event_id"],
            items=data["items"],
            buyer_name=data.get("buyer_name", ""),
            buyer_phone=data.get("buyer_phone", ""),
        )
        bust_ticketing_cache()
        booking = booking_get(booking_id=booking.id, user=request.user)
        return Response(self.OutputSerializer(booking).data, status=status.HTTP_201_CREATED)


_PosSaleListPaginatedResult = create_serializer_class(
    name="PosSaleListPaginatedResult",
    fields={
        "limit": serializers.IntegerField(),
        "offset": serializers.IntegerField(),
        "count": serializers.IntegerField(),
        "tickets_sold": serializers.IntegerField(),
        "next": serializers.URLField(required=False, allow_null=True),
        "previous": serializers.URLField(required=False, allow_null=True),
        "results": BookingOutputSerializer(many=True),
    },
)


class PosSaleListApi(AuthorizedAPIView):
    authorization_resource_code = "PosSale"
    authorization_action = "ticketing:pos_sale:list"

    Pagination = _Pages
    QuerySerializer = BookingListQuerySerializer
    PaginatedResultSerializer = _PosSaleListPaginatedResult
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PosSaleListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_pos_sale_list",
        tags=[OPENAPI_TAG_TICKETING],
        parameters=[QuerySerializer],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List point-of-sale sales",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        query = self.QuerySerializer(data=request.query_params.dict())
        query.is_valid(raise_exception=True)
        queryset = pos_sale_list(filters=cast(dict[str, Any], query.validated_data), user=request.user)
        tickets_sold = queryset.aggregate(total=Sum("items__quantity"))["total"] or 0
        response = get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=BookingOutputSerializer,
            queryset=queryset,
            request=request,
            view=self,
        )
        if isinstance(response.data, dict):
            response.data = OrderedDict(
                [
                    ("limit", response.data.get("limit")),
                    ("offset", response.data.get("offset")),
                    ("count", response.data.get("count")),
                    ("tickets_sold", tickets_sold),
                    ("next", response.data.get("next")),
                    ("previous", response.data.get("previous")),
                    ("results", response.data.get("results")),
                ]
            )
        return response
