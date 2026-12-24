from rest_framework import serializers
from .models import Messages
from dashboards.models import Friendship
from django.db.models import Q
from authentication.models import User

class MessageSerializer(serializers.ModelSerializer):
    chat_id = serializers.SerializerMethodField()
    sender = serializers.CharField(source='user_one.username')
    receiver = serializers.CharField(source='user_two.username')

    class Meta:
        model = Messages
        fields = '__all__'

    def get_chat_id(self, obj):
        # None once the two users are no longer friends.
        return self.context['chat_ids'].get(frozenset((obj.user_one_id, obj.user_two_id)))


class UserMessageSerializer(serializers.ModelSerializer):
    messages = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ('username', 'messages')

    def get_messages(self, obj):
        messages = (Messages.objects.filter(Q(user_one=obj) | Q(user_two=obj))
                    .select_related('user_one', 'user_two'))
        chat_ids = {
            frozenset((friendship.user_from_id, friendship.user_to_id)): friendship.freindship_id
            for friendship in Friendship.objects.filter(Q(user_from=obj) | Q(user_to=obj))
        }
        serializer = MessageSerializer(messages, many=True, context={'chat_ids': chat_ids})
        return serializer.data
