from django.contrib import admin
from .models import Conversation, ConversationParticipant, Message, Announcement, Notification
admin.site.register(Conversation)
admin.site.register(ConversationParticipant)
admin.site.register(Message)
admin.site.register(Announcement)
admin.site.register(Notification)
