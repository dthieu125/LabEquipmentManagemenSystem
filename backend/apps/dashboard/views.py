from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasBusinessPermission
from apps.dashboard.services import get_dashboard_summary


class DashboardSummaryView(APIView):
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_required = "dashboard.view"

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        return Response(get_dashboard_summary())
