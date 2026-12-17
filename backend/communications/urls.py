from django.urls import path
from .views import ConversationListCreateView, MessageListCreateView, AnnouncementListView, NotificationListView, NotificationReadView

urlpatterns = [
    path("conversations/", ConversationListCreateView.as_view(), name="conversation-list-create"),
    path("conversations/<int:conversation_id>/messages/", MessageListCreateView.as_view(), name="conversation-messages"),
    path("announcements/", AnnouncementListView.as_view(), name="announcement-list"),
    path("notifications/", NotificationListView.as_view(), name="notification-list"),
    path("notifications/<int:pk>/read/", NotificationReadView.as_view(), name="notification-read"),
]
