from typing import Any, cast
from uuid import UUID

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response

from core.api.pagination import LimitOffsetPagination, get_paginated_response
from core.api.schema import OPENAPI_ERRORS, OPENAPI_VALIDATION_ERRORS
from core.api.serializers import build_paginated_result_serializer, build_success_response_serializer
from core.api.utils import cache_api_response, idempotent
from core.api.views import AuthorizedAPIView
from core.ticketing.constants import CACHE_NAMESPACE, OPENAPI_TAG_TICKETING
from core.ticketing.selectors.catalog import payout_account_list, payout_request_list
from core.ticketing.serializers.finance import (
    BalanceOutputSerializer,
    PayoutAccountCreateInputSerializer,
    PayoutAccountOutputSerializer,
    PayoutAccountUpdateInputSerializer,
    PayoutRequestCreateInputSerializer,
    PayoutRequestListQuerySerializer,
    PayoutRequestOutputSerializer,
    PayoutReviewInputSerializer,
)
from core.ticketing.services import (
    balance_for_organizer,
    payout_account_create,
    payout_account_update,
    payout_request_approve,
    payout_request_create,
    payout_request_reject,
)
from core.ticketing.services.cache import bust_ticketing_cache


class _Pages(LimitOffsetPagination):
    default_limit = 25
    max_limit = 100


class BalanceApi(AuthorizedAPIView):
    authorization_resource_code = "Balance"
    authorization_action = "ticketing:balance:get"

    OutputSerializer = BalanceOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="BalanceSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_balance",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None, 404: None},
        summary="Get organizer balance",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        balance = balance_for_organizer(organizer_user=request.user)
        return Response(self.OutputSerializer(balance).data, status=status.HTTP_200_OK)


class PayoutAccountCreateApi(AuthorizedAPIView):
    authorization_resource_code = "PayoutAccount"
    authorization_action = "ticketing:payout_account:create"

    InputSerializer = PayoutAccountCreateInputSerializer
    OutputSerializer = PayoutAccountOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PayoutAccountCreateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_payout_account_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={201: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Create a payout account",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        account = payout_account_create(
            organizer_user=request.user,
            holder_name=data["holder_name"],
            provider=data["provider"],
            account_number=data["account_number"],
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(account).data, status=status.HTTP_201_CREATED)


class PayoutAccountListApi(AuthorizedAPIView):
    authorization_resource_code = "PayoutAccount"
    authorization_action = "ticketing:payout_account:list"

    Pagination = _Pages
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="PayoutAccountListPaginatedResult",
        item_serializer=PayoutAccountOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PayoutAccountListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_payout_account_list",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List payout accounts",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=PayoutAccountOutputSerializer,
            queryset=payout_account_list(user=request.user),
            request=request,
            view=self,
        )


class PayoutAccountUpdateApi(AuthorizedAPIView):
    authorization_resource_code = "PayoutAccount"
    authorization_action = "ticketing:payout_account:update"

    InputSerializer = PayoutAccountUpdateInputSerializer
    OutputSerializer = PayoutAccountOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PayoutAccountUpdateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_payout_account_update",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Update a payout account",
    )
    def patch(self, request, id: UUID) -> Response:
        serializer = self.InputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        account = payout_account_update(
            payout_account_id=id,
            organizer_user=request.user,
            data=data,
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(account).data, status=status.HTTP_200_OK)


class PayoutRequestCreateApi(AuthorizedAPIView):
    authorization_resource_code = "PayoutRequest"
    authorization_action = "ticketing:payout:create"

    InputSerializer = PayoutRequestCreateInputSerializer
    OutputSerializer = PayoutRequestOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PayoutRequestCreateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_payout_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        parameters=[
            OpenApiParameter(name="Idempotency-Key", type=str, location=OpenApiParameter.HEADER, required=True),
        ],
        responses={201: SuccessResponseSerializer, **OPENAPI_ERRORS},
        summary="Request a payout",
    )
    @idempotent(operation="ticketing_payout_create")
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        payout = payout_request_create(
            organizer_user=request.user,
            payout_account_id=data["payout_account_id"],
            amount_minor=data["amount"],
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(payout).data, status=status.HTTP_201_CREATED)


class PayoutRequestListApi(AuthorizedAPIView):
    authorization_resource_code = "PayoutRequest"
    authorization_action_any = ("ticketing:payout:list_all", "ticketing:payout:list")

    Pagination = _Pages
    QuerySerializer = PayoutRequestListQuerySerializer
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="PayoutRequestListPaginatedResult",
        item_serializer=PayoutRequestOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PayoutRequestListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_payout_list",
        tags=[OPENAPI_TAG_TICKETING],
        parameters=[QuerySerializer],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List payout requests",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        query = self.QuerySerializer(data=request.query_params.dict())
        query.is_valid(raise_exception=True)
        queryset = payout_request_list(filters=cast(dict[str, Any], query.validated_data), user=request.user)
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=PayoutRequestOutputSerializer,
            queryset=queryset,
            request=request,
            view=self,
        )


class PayoutRequestApproveApi(AuthorizedAPIView):
    authorization_resource_code = "PayoutRequest"
    authorization_action = "ticketing:payout:approve"

    InputSerializer = PayoutReviewInputSerializer
    OutputSerializer = PayoutRequestOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PayoutRequestApproveSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_payout_approve",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_ERRORS},
        summary="Approve a payout",
    )
    def post(self, request, id: UUID) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payout = payout_request_approve(
            payout_request_id=id,
            reviewed_by=request.user,
            admin_note=serializer.validated_data.get("admin_note", ""),
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(payout).data, status=status.HTTP_200_OK)


class PayoutRequestRejectApi(AuthorizedAPIView):
    authorization_resource_code = "PayoutRequest"
    authorization_action = "ticketing:payout:reject"

    InputSerializer = PayoutReviewInputSerializer
    OutputSerializer = PayoutRequestOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PayoutRequestRejectSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_payout_reject",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Reject a payout",
    )
    def post(self, request, id: UUID) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payout = payout_request_reject(
            payout_request_id=id,
            reviewed_by=request.user,
            admin_note=serializer.validated_data.get("admin_note", ""),
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(payout).data, status=status.HTTP_200_OK)
