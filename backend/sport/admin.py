from django.contrib import admin
from .models import PlayerProfile, Season, Competition, CompetitionEntry, Match, TrainingSession, TrainingAttendance
admin.site.register(PlayerProfile)
admin.site.register(Season)
admin.site.register(Competition)
admin.site.register(CompetitionEntry)
admin.site.register(Match)
admin.site.register(TrainingSession)
admin.site.register(TrainingAttendance)
