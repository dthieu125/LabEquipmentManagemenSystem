from typing import cast

from django.db import connection
from django.urls import reverse
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.services import is_administrator
from apps.common.releases import (
    RollbackDispatchError,
    dispatch_rollback,
    managed_release_metadata,
    public_release_metadata,
)
from apps.common.services import record_audit


class ApiRootView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(exclude=True)
    def get(self, request: Request) -> Response:
        return Response(
            {
                "name": "Lab Equipment Management API",
                "version": "v1",
                "health": request.build_absolute_uri(reverse("common:health")),
                "documentation": request.build_absolute_uri(reverse("api_docs")),
            }
        )


class HealthCheckView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()

    @extend_schema(exclude=True)
    def get(self, request: Request) -> Response:
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            return Response(
                {"status": "unhealthy", "database": "unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"status": "healthy", "database": "available"})


class ReleaseInfoView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()

    @extend_schema(exclude=True)
    def get(self, request: Request) -> Response:
        return Response(public_release_metadata())


class ReleaseManagementView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(exclude=True)
    def get(self, request: Request) -> Response:
        actor = cast(User, request.user)
        if not is_administrator(actor):
            return Response(
                {"detail": "Only a permanent administrator can manage releases."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(managed_release_metadata())


class ReleaseRollbackView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(exclude=True)
    def post(self, request: Request) -> Response:
        actor = cast(User, request.user)
        if not is_administrator(actor):
            return Response(
                {"detail": "Only a permanent administrator can request a rollback."},
                status=status.HTTP_403_FORBIDDEN,
            )
        target_version = str(request.data.get("target_version", "")).strip()
        try:
            dispatch_rollback(actor=actor, target_version=target_version)
        except RollbackDispatchError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        record_audit(
            actor=actor,
            action="release.rollback_requested",
            entity_type="release",
            entity_id=target_version,
            changes={"from_version": managed_release_metadata()["version"]},
        )
        return Response(
            {
                "detail": "Rollback request accepted by the deployment service.",
                "target_version": target_version,
            },
            status=status.HTTP_202_ACCEPTED,
        )
