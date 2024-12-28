"""The match API: create a match, control it and read it, from any program.

The website plays over WebSockets instead, which reach the same matches.
"""

from django.contrib.auth import get_user_model
from django.utils.translation import gettext
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import serializers, status
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from .engine import registry
from .engine.arsenal import ARENAS, CHARACTERS, STYLES
from .engine.computer import LEVELS
from .engine.pong import MAX_PADDLE_SPEED
from .invitations import are_friends, invite
from .models import Match, MatchPlayer
from .records import BALL_SPEEDS, get_table

User = get_user_model()

# Seen from the side of the table, where a smaller z is further up.
SPEEDS = {"up": -MAX_PADDLE_SPEED, "down": MAX_PADDLE_SPEED}
# In air hockey, mallets also move along the rink.
DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


class LivePlayerSerializer(serializers.Serializer):
    seat = serializers.IntegerField()
    user_id = serializers.IntegerField(allow_null=True)
    name = serializers.CharField()
    image_url = serializers.CharField(allow_null=True)
    character = serializers.CharField(allow_null=True)
    is_computer = serializers.BooleanField()
    character = serializers.CharField(allow_null=True)
    is_connected = serializers.BooleanField()
    score = serializers.IntegerField()


class LiveMatchSerializer(serializers.Serializer):
    id = serializers.CharField()
    game = serializers.CharField()
    mode = serializers.CharField()
    arena = serializers.CharField()
    style = serializers.CharField()
    status = serializers.ChoiceField(["waiting", "starting", "playing", "paused", "finished"])
    players = LivePlayerSerializer(many=True)
    winner = serializers.IntegerField(allow_null=True, help_text="Seat of the winner")
    tick = serializers.IntegerField(help_text="Game steps so far, 60 a second")
    state = serializers.DictField(help_text="Table, ball, paddles, orbs and effects")
    summary = serializers.DictField(allow_null=True)
    record_id = serializers.IntegerField(
        allow_null=True, help_text="Id of the saved result, for /api/matches/records/{id}"
    )


class NewMatchSerializer(serializers.Serializer):
    game = serializers.ChoiceField(
        list(registry.GAMES),
        default="pong",
        help_text='"four" is Pong for four players, online or against three computers. '
        '"hockey" is air hockey for two.',
    )
    mode = serializers.ChoiceField(["online", "private", "computer", "local"])
    level = serializers.ChoiceField(
        list(LEVELS), default="medium", help_text="Of the computer"
    )
    ball_speed = serializers.ChoiceField(
        list(BALL_SPEEDS),
        required=False,
        help_text="0, 1 or 2. Your game settings decide when it is left out. The computer's "
        "level sets its own.",
    )
    opponent = serializers.CharField(
        required=False, help_text="Username of the friend to invite to a private match"
    )
    names = serializers.ListField(
        child=serializers.CharField(max_length=30, allow_blank=True),
        max_length=2,
        required=False,
        help_text="Of the two people in a local match",
    )

    style = serializers.ChoiceField(
        list(STYLES),
        default="arcade",
        help_text="Arcade has attacks, orbs and a rule for each arena. Classic has none of them.",
    )
    arena = serializers.ChoiceField(
        list(ARENAS), required=False, help_text="A random one when it is left out"
    )
    characters = serializers.ListField(
        child=serializers.ChoiceField(list(CHARACTERS)),
        max_length=2,
        required=False,
        help_text="Yours, then in a local match your friend's, or the computer's. Random ones "
        "when they are left out.",
    )

    def validate(self, data):
        if data["mode"] == "private" and not data.get("opponent"):
            raise serializers.ValidationError({"opponent": [gettext("Choose a friend to invite.")]})
        if data["game"] == "four" and data["mode"] not in ("online", "computer"):
            raise serializers.ValidationError(
                {"mode": [gettext("Four players can only play online or against computers.")]}
            )
        if data["game"] == "hockey" and data["mode"] == "local":
            raise serializers.ValidationError(
                {"mode": [gettext("Air hockey can't be played by two people on one device.")]}
            )
        return data


class ControlSerializer(serializers.Serializer):
    action = serializers.ChoiceField(["move", "stop", "attack", "pause", "resume"])
    direction = serializers.ChoiceField(
        list(DIRECTIONS),
        required=False,
        help_text="For a move. It lasts until you stop. Only air hockey has left and right. In a "
        "match for four, up is to your right and down to your left, seen from behind your paddle.",
    )
    seat = serializers.IntegerField(
        required=False, help_text="In a local match, which of the two paddles"
    )

    def validate(self, data):
        if data["action"] == "move" and "direction" not in data:
            raise serializers.ValidationError({"direction": [gettext("Choose a direction.")]})
        return data


class RecordPlayerSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", default=None)
    image_url = serializers.CharField(source="user.image_url", default=None)

    class Meta:
        model = MatchPlayer
        fields = (
            "seat",
            "name",
            "username",
            "image_url",
            "is_computer",
            "score",
            "hits",
            "is_winner",
            "top_ball_speed",
            "paddle_distance",
            "pauses",
            "disconnects",
            "experience_gained",
            "level_after",
            "hit_zones",
            "conceded_zones",
            "character",
            "attacks",
            "orbs",
        )


class RecordSerializer(serializers.ModelSerializer):
    players = RecordPlayerSerializer(many=True)

    class Meta:
        model = Match
        fields = (
            "match_id",
            "game",
            "mode",
            "arena",
            "style",
            "level",
            "ball_speed",
            "ended_by",
            "match_start",
            "match_end",
            "seconds_played",
            "players",
            "summary",
        )


class MatchView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def error(self, message, code):
        return Response({"error": [message]}, status=code)

    def not_found(self):
        return self.error(gettext("Match not found"), status.HTTP_404_NOT_FOUND)


class MatchesView(MatchView):
    @extend_schema(
        description="List your live matches.",
        responses={200: LiveMatchSerializer(many=True)},
        tags=["Matches"],
    )
    def get(self, request):
        def list_mine():
            return [
                match.describe()
                for match in registry.matches.values()
                if match.seats_of(request.user.id)
            ]

        return Response(registry.on_event_loop(list_mine))

    @extend_schema(
        description=(
            "Create a match, or join one. An online match starts when a second player comes, or a "
            "fourth one in the game for four, and a private match when your friend joins. A computer or local match starts when you "
            "connect to it or send it your first command. Without a WebSocket, call the API at "
            "least every 20 seconds to stay in the match."
        ),
        request=NewMatchSerializer,
        responses={
            201: LiveMatchSerializer,
            400: OpenApiTypes.OBJECT,
            403: OpenApiResponse(description="You can only invite friends"),
            503: OpenApiResponse(description="Too many matches are running"),
        },
        tags=["Matches"],
    )
    def post(self, request):
        serializer = NewMatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        options, user = serializer.validated_data, request.user
        speed = options.get("ball_speed", get_table(user).game_difficulty)
        ball_speed = BALL_SPEEDS[speed]
        place = {"arena": options.get("arena"), "style": options["style"]}
        characters = options.get("characters") or [None]

        if options["mode"] == "private":
            friend = User.objects.filter(username=options["opponent"]).first()
            if friend is None or not are_friends(user.id, friend.id):
                return self.error(gettext("You can only invite friends"), status.HTTP_403_FORBIDDEN)

            def create():
                match = registry.add_private(user, friend, ball_speed, game=options["game"], **place)
                match.choose(match.add_user(user), characters[0])
                return self.enter(match)

            match = registry.on_event_loop(create)
            invite(user, friend, match["id"], options["game"])
            return Response(match, status=status.HTTP_201_CREATED)

        def create():
            if options["mode"] == "online":
                match, _ = registry.find_online(
                    user,
                    ball_speed,
                    game=options["game"],
                    character=characters[0],
                    **place,
                )
                self.enter(match)
                match.launch()
                return match.describe()
            names = [*options.get("names", ()), "", ""]
            match = registry.add_practice(
                user,
                options["mode"],
                options["level"],
                ball_speed,
                names,
                characters=characters,
                game=options["game"],
                **place,
            )
            return self.enter(match) if match else None

        match = registry.on_event_loop(create)
        if match is None:
            return self.error(
                gettext("Too many matches are running. Try again in a minute."),
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(match, status=status.HTTP_201_CREATED)

    def enter(self, match):
        match.touch(self.request.user.id)
        return match.describe()


MATCH_ID = OpenApiParameter("match_id", str, OpenApiParameter.PATH)


class LiveMatchView(MatchView):
    @extend_schema(
        description="Read a match: its players, score, ball and paddles.",
        parameters=[MATCH_ID],
        responses={200: LiveMatchSerializer, 404: OpenApiTypes.OBJECT},
        tags=["Matches"],
    )
    def get(self, request, match_id):
        def read():
            match = registry.matches.get(match_id)
            if match is None:
                return registry.results.get(match_id)
            match.touch(request.user.id)
            return match.describe()

        match = registry.on_event_loop(read)
        return Response(match) if match else self.not_found()

    @extend_schema(
        description="Leave a match. If you are playing against a person, they win.",
        parameters=[MATCH_ID],
        responses={204: None, 404: OpenApiTypes.OBJECT},
        tags=["Matches"],
    )
    def delete(self, request, match_id):
        def leave():
            match = registry.matches.get(match_id)
            if match is None or not match.seats_of(request.user.id):
                return False
            match.leave(request.user.id)
            return True

        if not registry.on_event_loop(leave):
            return self.not_found()
        return Response(status=status.HTTP_204_NO_CONTENT)


class JoinMatchView(MatchView):
    @extend_schema(
        description="Accept an invitation to a private match.",
        parameters=[MATCH_ID],
        request=None,
        responses={200: LiveMatchSerializer, 404: OpenApiTypes.OBJECT},
        tags=["Matches"],
    )
    def post(self, request, match_id):
        def join():
            match, _ = registry.join_private(match_id, request.user)
            if match is None:
                return None
            match.touch(request.user.id)
            match.launch()
            return match.describe()

        match = registry.on_event_loop(join)
        return Response(match) if match else self.not_found()


class ControlMatchView(MatchView):
    @extend_schema(
        description="Move your paddle, attack, pause or go on. The answer is the match as it is now.",
        parameters=[MATCH_ID],
        request=ControlSerializer,
        responses={
            200: LiveMatchSerializer,
            400: OpenApiTypes.OBJECT,
            404: OpenApiTypes.OBJECT,
            409: OpenApiResponse(description="This can't be done now"),
        },
        tags=["Matches"],
    )
    def post(self, request, match_id):
        serializer = ControlSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        command = serializer.validated_data

        def translate(game):
            """What the website would send for this command."""
            message = {"action": command["action"], "seat": command.get("seat")}
            if command["action"] not in ("move", "stop"):
                return message
            direction = command["direction"] if command["action"] == "move" else None
            if game == "hockey":
                x, z = DIRECTIONS.get(direction, (0, 0))
                message.update(action="mallet_move", x=x, z=z)
            elif direction:
                # A paddle can't go left or right, so it stops.
                message.update(action="paddle_move", speed=SPEEDS.get(direction, 0))
            else:
                message["action"] = "paddle_stop"
            return message

        def control():
            match = registry.matches.get(match_id)
            if match is None or not match.seats_of(request.user.id):
                return None, False
            match.touch(request.user.id)
            if match.is_practice:
                match.launch()
            was_done = match.control(request.user.id, translate(match.game.name))
            return match.describe(), was_done

        match, was_done = registry.on_event_loop(control)
        if match is None:
            return self.not_found()
        if not was_done:
            return self.error(gettext("This can't be done now"), status.HTTP_409_CONFLICT)
        return Response(match)


class MatchRecordView(MatchView):
    @extend_schema(
        description="Read a finished match: its players and the story of each point.",
        responses={200: RecordSerializer, 404: OpenApiTypes.OBJECT},
        tags=["Matches"],
    )
    def get(self, request, record_id):
        records = Match.objects.prefetch_related("players__user")
        return Response(RecordSerializer(get_object_or_404(records, match_id=record_id)).data)
