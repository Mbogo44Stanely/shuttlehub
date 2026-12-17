from django.contrib import admin
from .models import (CompetitionManager, CompetitionDivision, DrawParticipant,
                     CompetitionRound, EngineMatch, GameScore, CompetitionCourt, CompetitionEvent)

class GameScoreInline(admin.TabularInline):
    model = GameScore
    extra = 0
    readonly_fields = ["game_number", "score_a", "score_b", "winner_side"]

@admin.register(EngineMatch)
class EngineMatchAdmin(admin.ModelAdmin):
    list_display = ["division", "round", "match_number", "participant_a", "participant_b", "status", "scheduled_at"]
    list_filter = ["status", "division__competition"]
    inlines = [GameScoreInline]

admin.site.register(CompetitionManager)
admin.site.register(CompetitionDivision)
admin.site.register(DrawParticipant)
admin.site.register(CompetitionRound)
admin.site.register(CompetitionCourt)
admin.site.register(CompetitionEvent)
