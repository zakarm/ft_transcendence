from rest_framework import serializers
from authentication.models import User
from game.models import Match, UserAchievements
from .models import Friendship, Notification
from django.db.models import F, Q
from .utils import (get_total_games,
                    get_win_games,
                    get_lose_games,
                    get_monthly_game_stats,
                    get_total_minutes,
                    get_total_minutes_played,
                    get_recent_matches)
from django.utils import timezone
from .reports import (get_minutes_per_day)
from drf_spectacular.utils import extend_schema_field

class MatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Match
        # The profile pages list many matches, and don't show their summaries.
        exclude = ('summary',)

class MainDashboardSerializer(serializers.ModelSerializer):
    matches_as_user_one = serializers.SerializerMethodField()
    matches_as_user_two = serializers.SerializerMethodField()
    total_minutes = serializers.SerializerMethodField()
    recent_matches = serializers.SerializerMethodField()
    win_games = serializers.SerializerMethodField()
    lose_games = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'image_url',
                  'matches_as_user_one', 'matches_as_user_two', 'recent_matches',
                  'win_games', 'lose_games', 'total_minutes')

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_recent_matches(self, obj) -> list:
        return get_recent_matches(obj)

    @extend_schema_field(serializers.IntegerField())
    def get_win_games(self, obj) -> int:
        return get_win_games(obj)

    @extend_schema_field(serializers.IntegerField())
    def get_lose_games(self, obj) -> int:
        return get_lose_games(obj)

    @extend_schema_field(serializers.ListField(child=MatchSerializer()))
    def get_matches_as_user_one(self, obj) -> list:
        matches = Match.objects.filter(user_one=obj).order_by('-match_start')[:10]
        serializer = MatchSerializer(matches, many=True)
        return serializer.data

    @extend_schema_field(serializers.ListField(child=MatchSerializer()))
    def get_matches_as_user_two(self, obj) -> list:
        matches = Match.objects.filter(user_two=obj).order_by('-match_start')[:10]
        serializer = MatchSerializer(matches, many=True)
        return serializer.data

    @extend_schema_field(serializers.IntegerField())
    def get_total_minutes(self, obj) -> int:
        return get_total_minutes(obj)

class ProfileSerializer(serializers.ModelSerializer):
    total_games = serializers.SerializerMethodField()
    win_games = serializers.SerializerMethodField()
    lose_games = serializers.SerializerMethodField()
    monthly_stats = serializers.SerializerMethodField()
    all_time_minutes = serializers.SerializerMethodField()
    recent_matches = serializers.SerializerMethodField()
    achievements = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name',
                    'intro', 'quote', 'rank', 'level', 'score',
                    'location', 'total_games', 'win_games', 'image_url',
                    'lose_games', 'all_time_minutes', 'monthly_stats',
                    'recent_matches', 'achievements')

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_recent_matches(self, obj) -> list:
        return get_recent_matches(obj)

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_achievements(self, obj) -> list:
        """Names of the unlocked achievements, latest first."""
        return list(UserAchievements.objects.filter(user=obj).order_by('-achive_date')
                    .values_list('achievement__achievement_name', flat=True))

    @extend_schema_field(serializers.IntegerField())
    def get_total_games(self, obj) -> int:
        return get_total_games(obj)

    @extend_schema_field(serializers.IntegerField())
    def get_win_games(self, obj) -> int:
        return get_win_games(obj)

    @extend_schema_field(serializers.IntegerField())
    def get_lose_games(self, obj) -> int:
        return get_lose_games(obj)

    @extend_schema_field(serializers.JSONField())
    def get_monthly_stats(self, obj) -> dict:
        return get_monthly_game_stats(obj)

    def get_all_time_minutes(self, obj) -> int:
        return get_total_minutes_played(obj)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        return data

class PlayerProfileSerializer(ProfileSerializer):
    """Another player's profile, with what they are to the player looking at it."""
    relation = serializers.SerializerMethodField()
    head_to_head = serializers.SerializerMethodField()

    class Meta:
        model = User
        # An email address is only for its owner.
        fields = tuple(field for field in ProfileSerializer.Meta.fields if field != 'email') + (
            'is_online', 'relation', 'head_to_head')

    @extend_schema_field(serializers.CharField())
    def get_relation(self, obj) -> str:
        viewer = self.context['viewer']
        if viewer == obj:
            return 'self'
        friendship = Friendship.objects.filter(Q(user_from=viewer, user_to=obj) |
                                               Q(user_from=obj, user_to=viewer)).first()
        if not friendship:
            return 'none'
        sent = friendship.user_from_id == viewer.id
        blocked = (friendship.u_one_is_blocked_u_two, friendship.u_two_is_blocked_u_one)
        if blocked[0 if sent else 1]:
            return 'blocked'
        if any(blocked):
            return 'unavailable'
        if friendship.is_accepted:
            return 'friend'
        return 'sent' if sent else 'received'

    @extend_schema_field(serializers.DictField(child=serializers.IntegerField()))
    def get_head_to_head(self, obj) -> dict:
        """Matches between the two players, from the side of the one looking."""
        viewer = self.context['viewer']
        if viewer == obj:
            return None
        results = [match['result'] for match in get_recent_matches(viewer, None, opponent=obj)]
        return {'won': results.count('WIN'), 'lost': results.count('LOSS')}

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'image_url', 'is_online')

class FriendshipSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    is_user_from = serializers.SerializerMethodField()
    blocked = serializers.SerializerMethodField()
    class Meta:
        model = Friendship
        fields = ('user', 'freindship_id', 'is_accepted', 'blocked', 'is_user_from')

    @extend_schema_field(UserSerializer())
    def get_user(self, obj) -> list:
        user_data = obj.user_to if obj.user_from_id == self.context['id'] else obj.user_from

        serializer = UserSerializer(user_data)
        return serializer.data

    @extend_schema_field(serializers.BooleanField())
    def get_blocked(self, obj) -> bool:
        if obj.user_from_id == self.context['id']:
            blocked = obj.u_one_is_blocked_u_two
        else:
            blocked = obj.u_two_is_blocked_u_one
        return blocked

    @extend_schema_field(serializers.BooleanField())
    def get_is_user_from(self, obj) -> bool:
        return obj.user_from_id == self.context['id']

class FriendsSerializer(serializers.ModelSerializer):
    friends = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ('id', 'username', 'image_url', 'friends')

    @extend_schema_field(serializers.ListField(child=FriendshipSerializer()))
    def get_friends(self, obj) -> list:
        friends_data = Friendship.objects.filter((Q(user_from = obj)| Q(user_to= obj)) &
                                                 Q(u_one_is_blocked_u_two = False) &
                                                 Q(u_two_is_blocked_u_one = False)
                                                 ).select_related('user_from', 'user_to')
        serializer = FriendshipSerializer(friends_data, many=True, context = {'id': obj.id})
        return serializer.data

class BlockedFriendshipSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    blocked = serializers.SerializerMethodField()
    is_user_from = serializers.SerializerMethodField()

    class Meta:
        model = Friendship
        fields = ('user', 'is_accepted', 'blocked', 'is_user_from')

    @extend_schema_field(UserSerializer())
    def get_user(self, obj) -> dict:
        user_data = obj.user_to if obj.user_from_id == self.context['id'] else obj.user_from
        serializer = UserSerializer(user_data)
        return serializer.data

    @extend_schema_field(serializers.BooleanField())
    def get_blocked(self, obj) -> bool:
        if obj.user_from_id == self.context['id']:
            blocked = obj.u_one_is_blocked_u_two
        else:
            blocked = obj.u_two_is_blocked_u_one
        return blocked

    @extend_schema_field(serializers.BooleanField())
    def get_is_user_from(self, obj) -> bool:
        return obj.user_from_id == self.context['id']

class BlockedFriendsSerializer(serializers.ModelSerializer):
    friends = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ('id', 'username', 'image_url', 'friends')

    @extend_schema_field(serializers.ListField(child=BlockedFriendshipSerializer()))
    def get_friends(self, obj) -> list:
        friends_data = (Friendship.objects.filter(Q(user_from = obj)| Q(user_to= obj))
                        .select_related('user_from', 'user_to'))
        serializer = BlockedFriendshipSerializer(friends_data, many=True,
                                                 context = {'id': obj.id})
        return serializer.data


class NotificationSerializer(serializers.ModelSerializer):
    count = serializers.SerializerMethodField()
    class Meta:
        model = Notification
        fields = '__all__'

    @extend_schema_field(serializers.IntegerField())
    def get_count(self, obj) -> int:
        return self.context['count']

class NotificationUserSerializer(serializers.ModelSerializer):
    notifications = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ('id', 'username', 'notifications')

    @extend_schema_field(serializers.ListField(child=NotificationSerializer()))
    def get_notifications(self, obj) -> list:
        notifications_data = list(Notification.objects.filter(user = obj))
        serializer = NotificationSerializer(notifications_data, many = True, context={'count': len(notifications_data)})
        return serializer.data


class GameHistorySerializer(serializers.ModelSerializer):
    matches_as_user_one = serializers.SerializerMethodField()
    matches_as_user_two = serializers.SerializerMethodField()
    minutes_per_day = serializers.SerializerMethodField()
    matches = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'image_url',
                  'matches_as_user_one', 'matches_as_user_two',
                  'minutes_per_day', 'matches')

    def get_period_filters(self):
        now = timezone.localtime()
        filters = {'match_start__year': now.year}
        period = self.context['period']
        if period not in ('day', 'month', 'year'):
            return None
        if period in ('day', 'month'):
            filters['match_start__month'] = now.month
        if period == 'day':
            filters['match_start__day'] = now.day
        return filters

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_matches(self, obj) -> list:
        filters = self.get_period_filters()
        return [] if filters is None else get_recent_matches(obj, None, **filters)

    def get_period_matches(self, **player) -> list:
        filters = self.get_period_filters()
        if filters is None:
            return []
        matches = Match.objects.filter(**player, **filters)
        return MatchSerializer(matches, many=True).data

    @extend_schema_field(serializers.ListField(child=MatchSerializer()))
    def get_matches_as_user_one(self, obj) -> list:
        return self.get_period_matches(user_one=obj)

    @extend_schema_field(serializers.ListField(child=MatchSerializer()))
    def get_matches_as_user_two(self, obj) -> list:
        return self.get_period_matches(user_two=obj)

    @extend_schema_field(serializers.IntegerField())
    def get_minutes_per_day(self, obj) -> int:
        return get_minutes_per_day(obj, period=self.context['period'])
