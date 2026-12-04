from typing import Any, cast
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response

from core.api.schema import OPENAPI_ERRORS
from core.api.serializers import build_success_response_serializer
from core.api.views import AuthorizedAPIView
from core.ticketing.constants import OPENAPI_TAG_TICKETING
from core.ticketing.serializers.sales import PaymentOutputSerializer, PaymentSimulateInputSerializer
from core.ticketing.services import payment_create, payment_simulate
from core.ticketing.services.cache import bust_ticketing_cache


class PaymentCreateApi(AuthorizedAPIView):
    authorization_resource_code = "Payment"
    authorization_action = "ticketing:payment:create"

    OutputSerializer = PaymentOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PaymentCreateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_payment_create",
        tags=[OPENAPI_TAG_TICKETING],
        request=None,
        responses={201: SuccessResponseSerializer, **OPENAPI_ERRORS},
        summary="Start simulated payment",
    )
    def post(self, request, id: UUID) -> Response:
        payment = payment_create(attendee=request.user, booking_id=id)
        bust_ticketing_cache()
        return Response(self.OutputSerializer(payment).data, status=status.HTTP_201_CREATED)


class PaymentSimulateApi(AuthorizedAPIView):
    authorization_resource_code = "Payment"
    authorization_action = "ticketing:payment:simulate"

    InputSerializer = PaymentSimulateInputSerializer
    OutputSerializer = PaymentOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="PaymentSimulateSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="ticketing_payment_simulate",
        tags=[OPENAPI_TAG_TICKETING],
        request=InputSerializer,
        responses={200: SuccessResponseSerializer, **OPENAPI_ERRORS},
        summary="Simulate payment result",
    )
    def post(self, request, id: UUID) -> Response:
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        payment = payment_simulate(attendee=request.user, payment_id=id, outcome=data["outcome"])
        bust_ticketing_cache()
        return Response(self.OutputSerializer(payment).data, status=status.HTTP_200_OK)
