from django.contrib import admin
from .models import CampusTeam, TeamRosterMember, CompetitionPool, PoolTeam, TeamTie, TeamTieMatch

class RosterInline(admin.TabularInline):
    model = TeamRosterMember
    extra = 0

@admin.register(CampusTeam)
class CampusTeamAdmin(admin.ModelAdmin):
    list_display = ("name", "university", "competition", "gender", "status")
    list_filter = ("gender", "status")
    search_fields = ("name", "university__name", "competition__name")
    inlines = [RosterInline]

admin.site.register([CompetitionPool, PoolTeam, TeamTie, TeamTieMatch])
