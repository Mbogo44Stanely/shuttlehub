from django.contrib import admin
from .models import Organisation, OrganisationProfile
class ProfileInline(admin.StackedInline):
    model = OrganisationProfile
    extra = 0
@admin.register(Organisation)
class OrganisationAdmin(admin.ModelAdmin):
    list_display = ("name", "organisation_type", "parent", "status", "county")
    list_filter = ("organisation_type", "status", "county")
    search_fields = ("name", "slug", "town", "county")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ProfileInline]
admin.site.register(OrganisationProfile)
