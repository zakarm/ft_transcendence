from rest_framework.views import APIView
# from rest_
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication
from .serializer import (MainDashboardSerializer,
                         ProfileSerializer,
                         PlayerProfileSerializer,
                         FriendsSerializer,
                         UserSerializer,
                         BlockedFriendsSerializer,
                         NotificationUserSerializer,
                         GameHistorySerializer)
from .models import Friendship, Notification
from authentication.models import User
from rest_framework import status
from rest_framework.generics import GenericAPIView
from django.db.models import F, Q
from django.utils.translation import gettext
from career.ranks import get_crest
from ft_transcendence.calls import tell
from .notify import notify, push
from .utils import get_ranked_players, get_records
from django.contrib.auth.models import AnonymousUser
from django.conf import settings

class MainDashboardView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = MainDashboardSerializer

    def get(self, request):
        user = request.user
        serializer_data = self.serializer_class(instance=user)
        return Response(serializer_data.data)

class ProfileView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = ProfileSerializer

    def get(self, request):
        user = request.user
        serializer_data = self.serializer_class(instance=user)
        return Response(serializer_data.data)

class ProfileIdView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = PlayerProfileSerializer

    def get(self, request, username):
        try:
            user = User.objects.get(username=username)
            if user.is_deleted:
                return Response({'error': gettext('This account was deleted')}, status=status.HTTP_410_GONE)
            serializer_data = self.serializer_class(instance=user, context={'viewer': request.user})
            return Response(serializer_data.data)
        except User.objects.model.DoesNotExist:
            return Response({'error': gettext('User does not exist')}, status=status.HTTP_400_BAD_REQUEST)

class LeaderboardView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = None
    size = 100

    def get(self, request):
        """The best players, or with ?scope=friends the user and their friends."""
        records = get_records()
        ranked = list(enumerate(get_ranked_players(records), start=1))
        me = next((row for row in ranked if row[1].id == request.user.id), None)
        if request.query_params.get('scope') == 'friends':
            friendships = Friendship.objects.filter(
                Q(user_from=request.user) | Q(user_to=request.user), is_accepted=True,
                u_one_is_blocked_u_two=False, u_two_is_blocked_u_one=False)
            circle = {request.user.id}
            for friendship in friendships:
                circle.update((friendship.user_from_id, friendship.user_to_id))
            ranked = [row for row in ranked if row[1].id in circle]
        return Response({
            'players': [self.row(*row, records) for row in ranked[:self.size]],
            'me': self.row(*me, records) if me else None,
        })

    @staticmethod
    def row(rank, user, records):
        record = records[user.id]
        return {
            'rank': rank,
            'id': user.id,
            'username': user.username,
            'image_url': user.image_url,
            'is_online': user.is_online > 0,
            'level': user.level,
            'crest': get_crest('pong', user.level),
            'played': record['played'],
            'wins': record['wins'],
            'losses': record['played'] - record['wins'],
        }

class FriendsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = FriendsSerializer

    def get(self, request):
        user = request.user
        serializer = self.serializer_class(instance=user)
        return Response(serializer.data)

class UserSearchView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    def post(self, request):
        search = request.data.get('username_search') or ''
        queryset = (User.objects.filter(username__istartswith=search, is_active=True)
                    .exclude(id=request.user.id).order_by('username')[:50])
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

class RemoveFriendshipView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = FriendsSerializer

    def post(self, request):
        user_from = request.user
        username = request.data.get('username')

        try:
            user_remove = User.objects.get(username=username)
        except User.DoesNotExist:
            return Response({'error': gettext('User does not exist')}, status=status.HTTP_400_BAD_REQUEST)
        try:
            friendship = Friendship.objects.get(Q(user_from=user_from, user_to=user_remove)|
                                                Q(user_from=user_remove, user_to=user_from))
            if friendship.u_one_is_blocked_u_two == True or friendship.u_two_is_blocked_u_one == True:
                return Response({'error': gettext('Friendship blocked')}, status=status.HTTP_400_BAD_REQUEST)
            friendship.delete()
            Notification.objects.filter(
                Q(user=user_from, action_by=user_remove.username) |
                Q(user=user_remove, action_by=user_from.username),
                is_friend_notif=True,
            ).delete()
            for user in (user_from, user_remove):
                push(user)
            return Response({'success': gettext('Friendship removed')}, status=status.HTTP_200_OK)
        except Friendship.DoesNotExist:
            return Response({'error': gettext('Friendship does not exist')}, status=status.HTTP_400_BAD_REQUEST)

class AcceptFriendshipView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = FriendsSerializer

    def post(self, request):
        user_from = request.user
        username = request.data.get('username')
        try:
            user_accept = User.objects.get(username=username)
        except User.DoesNotExist:
            return Response({'error': gettext('User does not exist')}, status=status.HTTP_400_BAD_REQUEST)
        try:
            friendship = Friendship.objects.get(Q(user_from=user_from, user_to=user_accept)|
                                                Q(user_from=user_accept, user_to=user_from))
            if friendship.user_from == user_from and not friendship.is_accepted:
                return Response({'error': gettext('Waiting for the other player to accept')},
                                status=status.HTTP_400_BAD_REQUEST)
            if friendship.is_accepted == True:
                return Response({'error': gettext('Friendship already accepted')}, status=status.HTTP_400_BAD_REQUEST)
            elif friendship.u_one_is_blocked_u_two == True or friendship.u_two_is_blocked_u_one == True:
                return Response({'error': gettext('Friendship blocked')}, status=status.HTTP_400_BAD_REQUEST)
            friendship.is_accepted = True
            friendship.save()
            # The request is answered, so its notification has no use any more.
            Notification.objects.filter(user=user_from, is_friend_notif=True,
                                        action_by=user_accept.username).delete()
            push(user_from)
            notify(
                user_accept,
                title="Friend request accepted",
                message=f"{user_from.username} is now your friend.",
                image_url=user_from.image_url or User.dft_img,
                link=f"{settings.FRONTEND_HOST}/profile/{user_from.username}",
                action_by=user_from.username,
            )
            for user in (user_from, user_accept):
                tell("games.award_reached", user_id=user.id, names=["squad"])
            return Response({'success': gettext('Friendship accepted')}, status=status.HTTP_200_OK)
        except Friendship.DoesNotExist:
            return Response({'error': gettext('Friendship does not exist')}, status=status.HTTP_400_BAD_REQUEST)

class AddFriendshipView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = FriendsSerializer

    def post(self, request):
        user_from = request.user
        username = request.data.get('username')
        try:
            user_add = User.objects.get(username=username, is_active=True)
        except User.DoesNotExist:
            return Response({'error': gettext('User does not exist')}, status=status.HTTP_400_BAD_REQUEST)
        if user_from.id == user_add.id:
            return Response({'error': gettext("You can't add yourself as a friend")}, status=status.HTTP_400_BAD_REQUEST)
        elif Friendship.objects.filter(Q(user_from=user_from, user_to=user_add) |
                                     Q(user_from=user_add, user_to=user_from)).exists():
            return Response({'error': gettext('Friendship already exists')}, status=status.HTTP_400_BAD_REQUEST)
        try:

            friendship = Friendship.objects.create(user_from=user_from, user_to=user_add,
                                                   is_accepted = False)
            friendship.save()

            notify(
                user_add,
                title="Friend request",
                message=f"{user_from.username} sent you a friend request.",
                image_url=user_from.image_url or User.dft_img,
                link=f"{settings.FRONTEND_HOST}/profile/{user_from.username}",
                is_friend_notif=True,
                action_by=user_from.username,
            )
            return Response({'success': gettext('Friendship Added')}, status=status.HTTP_200_OK)
        except Friendship.DoesNotExist:
            return Response({'error': gettext('Friendship does not exist')}, status=status.HTTP_400_BAD_REQUEST)

def serialize_user(user):
    if isinstance(user, AnonymousUser):
        return None
    return {
        'id': user.id,
        'username': user.username,
        'image_url': user.image_url,
    }

class BlockFriendshipView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = FriendsSerializer

    def block_friend(self, friendship, user_from):
        if friendship.user_from == user_from:
            block_flag = 'u_one_is_blocked_u_two'
        else:
            block_flag = 'u_two_is_blocked_u_one'

        if getattr(friendship, block_flag):
            return Response({'error': gettext('Friend already blocked')}, status=status.HTTP_400_BAD_REQUEST)
        else:
            setattr(friendship, block_flag, True)
            friendship.save()
            for user in (friendship.user_from, friendship.user_to):
                push(user)
            return Response({'success': gettext('Friend blocked')}, status=status.HTTP_200_OK)

    def post(self, request):
        user_from = request.user
        username = request.data.get('username')
        try:
            user_accept = User.objects.get(username=username)
        except User.DoesNotExist:
            return Response({'error': gettext('User does not exist')}, status=status.HTTP_400_BAD_REQUEST)
        try:
            friendship = Friendship.objects.get(Q(user_from=user_from, user_to=user_accept)|
                                                Q(user_from=user_accept, user_to=user_from))
            return self.block_friend(friendship, user_from)
        except Friendship.DoesNotExist:
            return Response({'error': gettext('Friendship does not exist')}, status=status.HTTP_400_BAD_REQUEST)

class UnblockFriendshipView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = FriendsSerializer

    def unblock_friend(self, friendship, user_from):
        if friendship.user_from == user_from:
            block_flag = 'u_one_is_blocked_u_two'
        else:
            block_flag = 'u_two_is_blocked_u_one'

        if not getattr(friendship, block_flag):
            return Response({'error': gettext('Friend is not blocked')}, status=status.HTTP_400_BAD_REQUEST)
        else:
            setattr(friendship, block_flag, False)
            friendship.save()
            for user in (friendship.user_from, friendship.user_to):
                push(user)
            return Response({'success': gettext('Friend unblocked')}, status=status.HTTP_200_OK)

    def post(self, request):
        user_from = request.user
        username = request.data.get('username')
        try:
            user_accept = User.objects.get(username=username)
        except User.DoesNotExist:
            return Response({'error': gettext('User does not exist')}, status=status.HTTP_400_BAD_REQUEST)
        try:
            friendship = Friendship.objects.get(Q(user_from=user_from, user_to=user_accept)|
                                                Q(user_from=user_accept, user_to=user_from))
            return self.unblock_friend(friendship, user_from)
        except Friendship.DoesNotExist:
            return Response({'error': gettext('Friendship does not exist')}, status=status.HTTP_400_BAD_REQUEST)

class BlockedFriendsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = BlockedFriendsSerializer

    def get(self, request):
        user = request.user
        serializer = self.serializer_class(instance=user)
        return Response(serializer.data)

class GameHistoryReportView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = GameHistorySerializer

    def post(self, request):
        user = request.user
        period = request.data.get("period")
        context = {"period": period}
        serializer = self.serializer_class(instance=user, context=context)
        return Response(serializer.data)


class NotificationsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationUserSerializer

    def get(self, request):
        user = request.user
        serializer = self.serializer_class(instance=user)
        return Response(serializer.data)

    def delete(self, request):
        Notification.objects.filter(user=request.user).delete()
        push(request.user)
        return Response({'success': gettext('Notifications cleared')}, status=status.HTTP_200_OK)

class NotificationDetailView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def delete(self, request, notification_id):
        user = request.user
        try:
            notification = Notification.objects.get(notification_id=notification_id)
            if notification.user != request.user:
                return Response({'error': {gettext('You do not have permission to delete this notification')}}, status=status.HTTP_403_FORBIDDEN)
            notification.delete()
            push(user, notification_id)
            return Response({'success': {gettext('Notification deleted')}}, status=status.HTTP_200_OK)
        except Notification.DoesNotExist:
            return Response({'error': {gettext('Notification does not exist')}}, status=status.HTTP_404_NOT_FOUND)
