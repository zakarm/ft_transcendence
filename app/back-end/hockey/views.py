from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from . import records


class LeaderboardView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description="The best 50 players of air hockey, and your own place.",
        responses={200: OpenApiTypes.OBJECT},
        tags=["Air hockey"],
    )
    def get(self, request):
        return Response(records.get_leaderboard(request.user))
