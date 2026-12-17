from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
def health(request):
    return JsonResponse({"status":"ok","service":"Badminton Hub API","phase":1})
urlpatterns = [
    path("api/v1/team-competitions/", include("team_competitions.urls")),
    path("api/v1/competition-engine/", include("competition_engine.urls")),

    path("api/v1/finance/", include("finance.urls")),

    path("api/v1/communications/", include("communications.urls")),

    path("api/v1/sport/", include("sport.urls")),

 path("admin/", admin.site.urls),
 path("api/health/", health),
 path("api/v1/accounts/", include("apps.accounts.urls")),
 path("api/v1/organisations/", include("apps.organisations.urls")),
 path("api/v1/memberships/", include("apps.memberships.urls")),
]
