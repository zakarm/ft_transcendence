from game.models import Match, UserAchievements, Achievements
from drf_spectacular.utils import extend_schema_field, OpenApiTypes
from django.db.models import Count, F, Q
from authentication.models import User
from rest_framework import serializers
from dashboards.utils import (
    get_lose_games,
    get_win_games,
    get_tackles,
    get_scores,
    get_win_rate,
    get_recent_matches
)

class AchievementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Achievements
        fields = '__all__'

class StatisticsSerializer(serializers.ModelSerializer):
    top_player = serializers.SerializerMethodField()
    avg_score = serializers.SerializerMethodField()
    last_achiev = serializers.SerializerMethodField()
    loses = serializers.SerializerMethodField()
    wins = serializers.SerializerMethodField()
    scores = serializers.SerializerMethodField()
    tackles = serializers.SerializerMethodField()
    win_rate = serializers.SerializerMethodField()
    player_matches = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'top_player', 'avg_score', 'image_url', 'last_achiev',
                  'loses', 'wins', 'scores', 'tackles', 'win_rate', 'player_matches')

    @extend_schema_field(OpenApiTypes.STR)
    def get_top_player(self, obj) -> str:
        users_with_wins = (
            User.objects.filter(is_superuser=False, is_active=True)
            .annotate(
                wins_as_user_one=Count(
                    "match_user_one_set",
                    filter=Q(
                        match_user_one_set__score_user_one__gt=F(
                            "match_user_one_set__score_user_two"
                        )
                    ),
                    distinct=True,
                ),
                wins_as_user_two=Count(
                    "match_user_two_set",
                    filter=Q(
                        match_user_two_set__score_user_two__gt=F(
                            "match_user_two_set__score_user_one"
                        )
                    ),
                    distinct=True,
                ),
            )
            .annotate(total_wins=F("wins_as_user_one") + F("wins_as_user_two"))
        )

        most_wins_user = users_with_wins.order_by('-total_wins').first()
        return most_wins_user.username if most_wins_user else None

    @extend_schema_field(OpenApiTypes.FLOAT)
    def get_avg_score(self, obj) -> float:
        scores = [
            *Match.objects.filter(user_one=obj).values_list('score_user_one', flat=True),
            *Match.objects.filter(user_two=obj).values_list('score_user_two', flat=True),
        ]
        return sum(scores) / len(scores) if scores else None

    @extend_schema_field(AchievementSerializer)
    def get_last_achiev(self, obj) -> AchievementSerializer:
        last_achievement = UserAchievements.objects.filter(user_id=obj.id).order_by('-achive_date').first()
        if last_achievement:
            return AchievementSerializer(instance=Achievements.objects.get(achievement_id=last_achievement.achievement_id)).data
        else :
            return None

    @extend_schema_field(OpenApiTypes.INT)
    def get_loses(self, obj) -> int:
        return get_lose_games(obj)

    @extend_schema_field(OpenApiTypes.INT)
    def get_wins(self, obj) -> int:
        return get_win_games(obj)

    @extend_schema_field(OpenApiTypes.INT)
    def get_tackles(self, obj) -> int:
        return get_tackles(obj)

    @extend_schema_field(OpenApiTypes.INT)
    def get_scores(self, obj) -> int:
        return get_scores(obj)

    @extend_schema_field(OpenApiTypes.FLOAT)
    def get_win_rate(self, obj) -> float:
        return get_win_rate(obj)

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_player_matches(self, obj) -> list:
        return get_recent_matches(obj, None)
