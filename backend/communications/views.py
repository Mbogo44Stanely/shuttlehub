from django.utils import timezone
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied, ValidationError
from .models import Conversation, ConversationParticipant, Message, Announcement, Notification
from .serializers import *

class ConversationListCreateView(generics.ListCreateAPIView):
    serializer_class = ConversationSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Conversation.objects.filter(participants=self.request.user).distinct()
    def perform_create(self, serializer):
        conversation = serializer.save(created_by=self.request.user)
        ConversationParticipant.objects.get_or_create(conversation=conversation, user=self.request.user, defaults={"is_admin": True})

class MessageListCreateView(generics.ListCreateAPIView):
    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_conversation(self):
        conversation = Conversation.objects.filter(pk=self.kwargs["conversation_id"], participants=self.request.user).first()
        if not conversation:
            raise PermissionDenied("You are not a participant in this conversation.")
        return conversation
    def get_queryset(self):
        return Message.objects.filter(conversation=self.get_conversation(), deleted_at__isnull=True).select_related("sender")
    def perform_create(self, serializer):
        serializer.save(conversation=self.get_conversation(), sender=self.request.user)

class AnnouncementListView(generics.ListAPIView):
    serializer_class = AnnouncementSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = Announcement.objects.filter(published=True)

class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

class NotificationReadView(generics.UpdateAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["patch"]
    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)
    def perform_update(self, serializer):
        serializer.save(read_at=timezone.now())
