import sys
from django.utils import timezone
from django.utils.translation import gettext, gettext_lazy
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from authentication.confirmation import confirm_identity
from authentication.models import User
from dashboards.serializer import MatchSerializer
from ft_transcendence.calls import call
from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator, MinLengthValidator
from .achievements import list_achievements
from .engine.arsenal import STYLES
from .models import (
    Tournaments,
    Tournamentsmatches,
    Match,
    GameTable,
    UserAchievements,
)
from rest_framework import serializers


class TournamentsmatchesSerializer(serializers.ModelSerializer):
    match = MatchSerializer()

    class Meta:
        model = Tournamentsmatches
        fields = "__all__"


class TournamentsSerializer(serializers.ModelSerializer):
    creator = serializers.CharField(source="created_by.username", default=None, read_only=True)

    class Meta:
        model = Tournaments
        fields = "__all__"


class UserTournamentsSerializer(serializers.ModelSerializer):
    all_tournaments = serializers.SerializerMethodField()
    ongoing_tournaments = serializers.SerializerMethodField()
    completed_tournaments = serializers.SerializerMethodField()
    my_tournaments = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "username",
            "email",
            "first_name",
            "last_name",
            "all_tournaments",
            "ongoing_tournaments",
            "completed_tournaments",
            "my_tournaments",
        )

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_all_tournaments(self, obj) -> list:
        tournaments = Tournaments.objects.select_related("created_by")
        serializer = TournamentsSerializer(tournaments, many=True)
        return serializer.data

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_ongoing_tournaments(self, obj) -> list:
        tournaments = Tournaments.objects.filter(tournament_end__isnull=True).select_related("created_by")
        serializer = TournamentsSerializer(tournaments, many=True)
        return serializer.data

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_completed_tournaments(self, obj) -> list:
        tournaments = Tournaments.objects.filter(tournament_end__isnull=False).select_related("created_by")
        serializer = TournamentsSerializer(tournaments, many=True)
        return serializer.data

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_my_tournaments(self, obj) -> list:
        tournaments = Tournaments.objects.filter(created_by=obj).select_related("created_by")
        serializer = TournamentsSerializer(tournaments, many=True)
        return serializer.data


class TournamentCreationSerializer(serializers.Serializer):
    tournament_name = serializers.CharField(max_length=30)
    game_difficulty = serializers.IntegerField()
    tournament_image = serializers.URLField(
        required=False, allow_blank=True, max_length=350
    )
    style = serializers.ChoiceField(list(STYLES), default="arcade")

    def validate_tournament_name(self, value):
        if Tournaments.objects.filter(tournament_name=value).exists():
            error = gettext("Tournament with this name already exists.")
            raise serializers.ValidationError(error)
        return value

    def validate_game_difficulty(self, value):
        if value not in [0, 1, 2]:
            error = gettext("Game difficulty accept only [0, 1, 2] values.")
            raise serializers.ValidationError(error)
        return value

    def create(self, validated_data):
        tour_data = Tournaments.objects.create(
            tournament_name=validated_data["tournament_name"],
            # The front end shows its own cover when there is none
            image_url=validated_data.get("tournament_image", ""),
            game_difficulty=validated_data["game_difficulty"],
            style=validated_data["style"],
            tournament_start=timezone.now(),
            crated_by_me=True,
            created_by=self.context["request"].user,
            participantsJoined=0,
        )
        return tour_data


class UserAchievementsSerializer(serializers.ModelSerializer):
    tournament = serializers.SerializerMethodField()
    match = serializers.SerializerMethodField()
    achievements = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("username", "id", "tournament", "match", "achievements")

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_achievements(self, obj) -> list:
        return list_achievements(obj)

    def get_achievement(self, obj, type: str, names: list) -> dict:
        unlocked = set(
            UserAchievements.objects.filter(
                user=obj, achievement__achievement_type=type
            ).values_list("achievement__achievement_name", flat=True)
        )
        return {name: name in unlocked for name in names}

    @extend_schema_field(serializers.DictField(child=serializers.BooleanField()))
    def get_tournament(self, obj) -> dict:
        return self.get_achievement(
            obj, "tournament", ["early", "unstoppable", "front"]
        )

    @extend_schema_field(serializers.DictField(child=serializers.BooleanField()))
    def get_match(self, obj) -> dict:
        return self.get_achievement(obj, "match", ["speedy", "win20", "king"])


class GameTableUpdateSerializer(serializers.ModelSerializer):
    """Validates the game part of the settings form."""

    color = {"regex": r"^#[0-9a-fA-F]{6}$", "required": False}
    table_color = serializers.RegexField(**color)
    ball_color = serializers.RegexField(**color)
    paddle_color = serializers.RegexField(**color)
    game_difficulty = serializers.IntegerField(
        min_value=0, max_value=2, required=False
    )
    # The form sends the camera position as "current_table_view".
    current_table_view = serializers.RegexField(
        regex=r"^-?\d+(\.\d+)?(,-?\d+(\.\d+)?){2}$",
        source="table_position",
        required=False,
    )

    class Meta:
        model = GameTable
        fields = (
            "table_color",
            "ball_color",
            "paddle_color",
            "game_difficulty",
            "current_table_view",
        )


only_alphabet_validator = RegexValidator(
    regex=r"^[a-zA-Z]*$", message=gettext_lazy("Only alphabetic characters are allowed.")
)

reg_validator = RegexValidator(
    regex="^[a-zA-Z0-9_ ]*$",
    message=gettext_lazy(
        "Username or display name can only contain alphanumeric characters and underscores."
    ),
    code="invalid_username",
)

class GameSettingsSerializer(serializers.ModelSerializer):
    country = serializers.SerializerMethodField()
    city = serializers.SerializerMethodField()
    game_table = serializers.SerializerMethodField()
    email = serializers.EmailField(min_length=8, max_length=55, required=False)
    username = serializers.CharField(min_length=3, max_length=30, required=False,
                                    validators=[reg_validator])
    first_name = serializers.CharField(min_length=3, max_length=30, required=False,
                                    validators=[only_alphabet_validator])
    last_name = serializers.CharField(min_length=3, max_length=30, required=False,
                                    validators=[only_alphabet_validator])
    display_name = serializers.CharField(min_length=3, max_length=30, required=False,
                                        validators=[reg_validator])
    quote = serializers.CharField(max_length=25, required=False, allow_blank=True)
    intro = serializers.CharField(max_length=45, required=False, allow_blank=True)
    is_2fa_enabled = serializers.BooleanField(required=False)
    new_password = serializers.CharField(
        write_only=True, max_length=100, min_length=8, required=False, allow_blank=True
    )
    # Proof that the owner asks for a change of password, email address or 2FA
    current_password = serializers.CharField(write_only=True, max_length=100, required=False)
    otp = serializers.CharField(write_only=True, max_length=6, required=False)

    class Meta:
        model = User
        fields = (
            "first_name",
            "last_name",
            "username",
            "display_name",
            "image_url",
            "email",
            "country",
            "city",
            "quote",
            "intro",
            "game_table",
            "is_local",
            "is_2fa_enabled",
            "new_password",
            "current_password",
            "otp",
        )

    def validate_email(self, value):
        user = self.instance
        if User.objects.filter(email=value).exclude(id=user.id).exists():
            raise serializers.ValidationError(gettext("User with this email already exists."))
        return value
    
    def validate_username(self, value):
        if User.objects.filter(username=value).exclude(id=self.instance.id).exists():
            raise serializers.ValidationError(gettext("This username is already taken."))
        return value

    def validate_display_name(self, value):
        if User.objects.filter(display_name=value).exclude(id=self.instance.id).exists():
            raise serializers.ValidationError(gettext("This display name is already taken."))
        return value

    def validate_is_2fa_enabled(self, value):
        if value and not self.instance.two_fa_secret_key:
            raise serializers.ValidationError(gettext("Scan the QR code before enabling 2FA."))
        return value

    def validate_new_password(self, value):
        if value == "":
            raise serializers.ValidationError(gettext("This field may not be blank."))
        validate_password(value, self.instance)
        return value

    def validate(self, data):
        user = self.instance
        password = data.pop("current_password", None)
        code = data.pop("otp", None)
        if (
            "new_password" in data
            or data.get("email", user.email) != user.email
            # Turning 2FA on counts too: with a code of their own, a thief would not need the password.
            or data.get("is_2fa_enabled", user.is_2fa_enabled) != user.is_2fa_enabled
        ):
            confirm_identity(user, password, code)
        return data
    
    @extend_schema_field(serializers.CharField())
    def get_city(self, obj) -> str:
        if obj.location:
            if "/" in obj.location:
                return obj.location.split("/", 1)[1]
            else:
                return ""
        return ""

    @extend_schema_field(serializers.CharField())
    def get_country(self, obj) -> str:
        if obj.location:
            if "/" in obj.location:
                return obj.location.split("/")[0]
            else:
                return obj.location
        return ""

    @extend_schema_field(serializers.DictField())
    def get_game_table(self, obj) -> dict:
        return call("games.get_table", user_id=obj.id)

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        game_table_representation = representation.pop("game_table", {})
        if game_table_representation:
            for key, value in game_table_representation.items():
                representation[key] = value
        return representation
