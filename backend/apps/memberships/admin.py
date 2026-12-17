from django.contrib import admin
from .models import Membership, Affiliation
@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "membership_type", "organisation", "status", "joined_at")
    list_filter = ("membership_type", "status")
    search_fields = ("user__email", "membership_number", "organisation__name")
@admin.register(Affiliation)
class AffiliationAdmin(admin.ModelAdmin):
    list_display = ("user", "organisation", "status", "is_primary", "started_at")
    list_filter = ("status", "is_primary")
    search_fields = ("user__email", "organisation__name")
