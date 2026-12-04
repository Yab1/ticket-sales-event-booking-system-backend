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
from core.ticketing.selectors.catalog import event_get, event_list
from core.ticketing.serializers.catalog import (
    EventCreateInputSerializer,
    EventListQuerySerializer,
    EventOutputSerializer,
    EventUpdateInputSerializer,
)
from core.ticketing.services import event_cancel, event_create, event_publish, event_update
from core.ticketing.services.cache import bust_ticketing_cache


class _Pages(LimitOffsetPagination):
    default_limit = 25
    max_limit = 100


class EventCreateApi(AuthorizedAPIView):
    authorization_resource_code = "Event"
    authorization_action = "ticketing:event:create"

    InputSerializer = EventCreateInputSerializer
    OutputSerializer = EventOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="EventCreateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_event_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={201: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Create event",
    )
    def post(self, request) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        event = event_create(
            organizer_user=request.user,
            title=data["title"],
            description=data["description"],
            category=data["category"],
            venue=data["venue"],
            starts_at=data["starts_at"],
            ends_at=data["ends_at"],
            cover_image=data.get("cover_image"),
        )
        bust_ticketing_cache()
        return Response(self.OutputSerializer(event, context={"request": request}).data, status=status.HTTP_201_CREATED)


class EventListApi(AuthorizedAPIView):
    """Published events are public; authenticated users also see their own drafts."""

    permission_classes = [AllowAny]
    authorization_resource_code = "Event"

    Pagination = _Pages
    QuerySerializer = EventListQuerySerializer
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="EventListPaginatedResult",
        item_serializer=EventOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="EventListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="ticketing_event_list",
        tags=[OPENAPI_TAG_TICKETING],
        parameters=[QuerySerializer],
        responses={200: SuccessResponseSerializer, 403: None},
        summary="List events",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE)
    def get(self, request) -> Response:
        query = self.QuerySerializer(data=request.query_params.dict())
        query.is_valid(raise_exception=True)
        queryset = event_list(filters=cast(dict[str, Any], query.validated_data), user=request.user)
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=EventOutputSerializer,
            queryset=queryset,
            request=request,
            view=self,
        )


class EventGetApi(AuthorizedAPIView):
    """Published event detail is public; drafts stay limited by visibility rules."""

    permission_classes = [AllowAny]
    authorization_resource_code = "Event"

    OutputSerializer = EventOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="EventGetSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_event_get",
        tags=[OPENAPI_TAG_TICKETING],
        responses={200: SuccessResponseSerializer, 403: None, 404: None},
        summary="Get event",
    )
    @cache_api_response(namespace=CACHE_NAMESPACE, resource_id_kwarg="id")
    def get(self, request, id: str) -> Response:
        event = event_get(event_id=id, user=request.user)
        return Response(self.OutputSerializer(event, context={"request": request}).data, status=status.HTTP_200_OK)


class EventUpdateApi(AuthorizedAPIView):
    authorization_resource_code = "Event"
    authorization_action = "ticketing:event:update"

    InputSerializer = EventUpdateInputSerializer
    OutputSerializer = EventOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="EventUpdateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_event_update",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Update event",
    )
    def patch(self, request, id: UUID) -> Response:
        serializer = self.InputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        event = event_update(event_id=id, organizer_user=request.user, data=data)
        bust_ticketing_cache()
        event = event_get(event_id=event.id, user=request.user)
        return Response(self.OutputSerializer(event, context={"request": request}).data, status=status.HTTP_200_OK)


class EventPublishApi(AuthorizedAPIView):
    authorization_resource_code = "Event"
    authorization_action = "ticketing:event:publish"

    OutputSerializer = EventOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="EventPublishSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_event_publish",
        tags=[OPENAPI_TAG_TICKETING],
        request=None,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Publish event",
    )
    def post(self, request, id: UUID) -> Response:
        event_publish(event_id=id, organizer_user=request.user)
        bust_ticketing_cache()
        event = event_get(event_id=id, user=request.user)
        return Response(self.OutputSerializer(event, context={"request": request}).data, status=status.HTTP_200_OK)


class EventCancelApi(AuthorizedAPIView):
    authorization_resource_code = "Event"
    authorization_action = "ticketing:event:cancel"

    OutputSerializer = EventOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="EventCancelSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_event_cancel",
        tags=[OPENAPI_TAG_TICKETING],
        request=None,
        responses={200: SuccessResponseSerializer, **OPENAPI_VALIDATION_ERRORS},
        summary="Cancel event",
    )
    def post(self, request, id: UUID) -> Response:
        event_cancel(event_id=id, organizer_user=request.user)
        bust_ticketing_cache()
        event = event_get(event_id=id, user=request.user)
        return Response(self.OutputSerializer(event, context={"request": request}).data, status=status.HTTP_200_OK)
