from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from game.models import Tournaments

from .results import get_results


class TournamentResultsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description="The matches of a finished tournament, and whether the blockchain has the "
        "same scores.",
        responses={200: OpenApiTypes.OBJECT, 401: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
        tags=["Tournaments"],
    )
    def get(self, request, tournament_id):
        finished = Tournaments.objects.filter(tournament_end__isnull=False)
        return Response(get_results(get_object_or_404(finished, pk=tournament_id)))
