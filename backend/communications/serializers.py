from rest_framework import serializers
from .models import Conversation, ConversationParticipant, Message, Announcement, Notification

class ConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Conversation
        fields = ["id", "title", "kind", "created_by", "participants", "created_at", "updated_at"]
        read_only_fields = ["created_by", "participants"]

class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "conversation", "sender", "body", "created_at", "edited_at"]
        read_only_fields = ["sender", "created_at", "edited_at"]

class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = "__all__"
        read_only_fields = ["created_by", "published_at"]

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = "__all__"
        read_only_fields = ["user", "created_at"]
