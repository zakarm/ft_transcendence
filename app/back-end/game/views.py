import re

from django.utils.translation import gettext
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema

from ft_transcendence.calls import call

from .achievements import award_past_matches
from .serializer import (
    GameSettingsSerializer,
    GameTableUpdateSerializer,
    TournamentCreationSerializer,
    UserTournamentsSerializer,
    UserAchievementsSerializer,
)


class TournamentsDataView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description="Retrieve tournament data",
        responses={
            200: UserTournamentsSerializer(),
            401: OpenApiTypes.OBJECT,
        },
        tags=["Tournaments"],
    )
    def get(self, request, *args, **kwargs):
        user = request.user
        serializer = UserTournamentsSerializer(instance=user)
        return Response(serializer.data)


class AchievementsDataViews(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description="Retrieve user achievements",
        request=None,
        responses={
            200: UserAchievementsSerializer(many=False),
            401: OpenApiTypes.OBJECT,
        },
        tags=["Achievements"],
    )
    def get(self, request):
        user = request.user
        award_past_matches(user)
        serializer = UserAchievementsSerializer(instance=user)
        return Response(serializer.data)


class CreateTournament(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description="Create a new tournament",
        request=TournamentCreationSerializer,
        responses={
            200: {
                "description": "Tournament created",
                "content": {"application/json": {}},
            },
            400: {"description": "Bad request", "content": {"application/json": {}}},
            401: OpenApiTypes.OBJECT,
        },
        tags=["Tournaments"],
    )
    def post(self, request):
        context_ = {"request": request}
        serializer = TournamentCreationSerializer(data=request.data, context=context_)
        if serializer.is_valid():
            serializer.save()
            res_message = {"success": gettext("Tournament created")}
            return Response(res_message, status=status.HTTP_201_CREATED)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class GameSettingsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description="Retrieve game settings for the authenticated user.",
        responses={
            200: GameSettingsSerializer,
            401: OpenApiTypes.OBJECT,
        },
        tags=["Settings"],
    )
    def get(self, request):
        user = request.user
        serializer = GameSettingsSerializer(instance=user)
        return Response(serializer.data)

    @extend_schema(
        description="Update game settings for the authenticated user.",
        request=GameSettingsSerializer,
        responses={
            200: {"description": "Settings updated successfully"},
            401: OpenApiTypes.OBJECT,
        },
        tags=["Settings"],
    )
    def put(self, request):
        user = request.user
        serializer = GameSettingsSerializer(
            instance=user, data=request.data, partial=True
        )
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        table_serializer = GameTableUpdateSerializer(data=request.data)
        if not table_serializer.is_valid():
            return Response(
                table_serializer.errors, status=status.HTTP_400_BAD_REQUEST
            )

        changes = dict(serializer.validated_data)
        old_country, _, old_city = (user.location or "").partition("/")
        country = request.data.get("country")
        city = request.data.get("city")
        for field, value in (("country", country), ("city", city)):
            error = self.location_error(field, value) if value else None
            if error:
                return Response(
                    {field: [error]}, status=status.HTTP_400_BAD_REQUEST
                )
        if country or city:
            if country and country != old_country:
                old_city = ""
            country = country or old_country
            city = city or old_city
            changes["location"] = f"{country}/{city}" if city else country

        new_password = changes.pop("new_password", None)
        old_username = user.username
        for field, value in changes.items():
            setattr(user, field, value)
        update_fields = list(changes)
        if new_password:
            user.set_password(new_password)
            update_fields.append("password")
        # The account comes last. If another service can't be reached, the player can send all of it again.
        call("games.save_table", user_id=user.id, **table_serializer.validated_data)
        if user.username != old_username:
            call("social.rename_player", old=old_username, new=user.username)
        if update_fields:
            user.save(update_fields=update_fields)
        return Response({"success": gettext("Settings updated")}, status=status.HTTP_200_OK)

    @staticmethod
    def location_error(field, value):
        name = field.capitalize()
        separator = "/" if field == "country" else ""
        if not isinstance(value, str) or re.search(f"[<>{separator}]", value):
            return f"{name} name contains invalid characters"
        if len(value) < 2:
            return f"{name} name must be at least 2 characters"
        if len(value) > 49:
            return f"{name} name must be at most 49 characters"
        return None
