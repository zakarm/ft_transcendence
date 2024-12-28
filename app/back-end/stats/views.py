from zoneinfo import ZoneInfo

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from authentication.models import User
from game.models import Match

from .match import get_match_statistics
from .platform import get_platform_statistics
from .player import MODES, PERIODS, get_highlights, get_player_statistics


class FiltersSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(list(MODES), default="ranked")
    period = serializers.ChoiceField(
        list(PERIODS), default="all", help_text="The last days to count, or all"
    )
    timezone = serializers.CharField(
        required=False, help_text="Such as Africa/Casablanca, to tell on which day a match was"
    )

    def validate_timezone(self, name):
        try:
            return ZoneInfo(name)
        except (ValueError, OSError, KeyError):
            # An unknown name only moves a few matches to the next hour or day.
            return None


class StatsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_player(self, username):
        """Without a name, the player who asks."""
        if not username:
            return self.request.user
        return get_object_or_404(User, username=username, is_active=True)


class PlayerStatisticsView(StatsView):
    @extend_schema(
        description="How a player plays: results, play style, records, progress and opponents.",
        parameters=[FiltersSerializer],
        responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
        tags=["Statistics"],
    )
    def get(self, request, username=None):
        filters = FiltersSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return Response(
            get_player_statistics(
                self.get_player(username),
                filters.validated_data["mode"],
                filters.validated_data["period"],
                filters.validated_data.get("timezone"),
            )
        )


class PlayerHighlightsView(StatsView):
    @extend_schema(
        description="The most telling figures of a player's ranked matches.",
        responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
        tags=["Statistics"],
    )
    def get(self, request, username=None):
        return Response(get_highlights(self.get_player(username)))


class MatchStatisticsView(StatsView):
    @extend_schema(
        description="A finished match: every point, and what each player did.",
        responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
        tags=["Statistics"],
    )
    def get(self, request, match_id):
        matches = Match.objects.prefetch_related("players__user")
        return Response(get_match_statistics(get_object_or_404(matches, match_id=match_id)))


class PlatformStatisticsView(StatsView):
    @extend_schema(
        description="Totals and records of all players.",
        responses={200: OpenApiTypes.OBJECT},
        tags=["Statistics"],
    )
    def get(self, request):
        return Response(get_platform_statistics())
