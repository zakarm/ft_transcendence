from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from authentication.models import User

from . import history
from .summary import get_career


class HistoryFilters(serializers.Serializer):
    game = serializers.ChoiceField(history.GAMES, required=False)
    mode = serializers.ChoiceField(history.MODES, required=False)
    result = serializers.ChoiceField(history.RESULTS, required=False)


class HistoryQuery(HistoryFilters):
    before = serializers.IntegerField(
        required=False, help_text="Only matches before this id, the `next` of the last answer"
    )


class CareerBase(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_player(self, username):
        """Without a name, the player who asks."""
        if not username:
            return self.request.user
        return get_object_or_404(User, username=username, is_active=True)


class CareerView(CareerBase):
    @extend_schema(
        description="A player's rank in each game, badges and totals.",
        responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
        tags=["Career"],
    )
    def get(self, request, username=None):
        return Response(get_career(self.get_player(username), request.user))


class CareerMatchesView(CareerBase):
    @extend_schema(
        description="A player's matches in all games, newest first, 20 at a time.",
        parameters=[HistoryQuery],
        responses={200: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
        tags=["Career"],
    )
    def get(self, request, username=None):
        query = HistoryQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        filters = dict(query.validated_data)
        before = filters.pop("before", None)
        seats = history.filter_seats(self.get_player(username), **filters)
        page = history.get_page(seats, before)
        if not before:
            page["totals"] = history.get_totals(seats)
        return Response(page)
