from django.urls import path
from .views import (
    CompetitionManagerListCreateView, DivisionListCreateView, DrawGenerateView,
    DivisionDetailView, DivisionDrawView, MatchListView, RecordResultView,
    ScheduleMatchView, CourtListCreateView, StandingsView, CompetitionEventListView,
)
from .views import (
    LiveMatchStateView,
    LiveMatchStartView,
    LiveMatchPointView,
)

urlpatterns = [
    path("matches/<uuid:match_id>/live/", LiveMatchStateView.as_view(), name="live-match-state"),
    path("matches/<uuid:match_id>/live/start/", LiveMatchStartView.as_view(), name="live-match-start"),
    path("matches/<uuid:match_id>/live/point/", LiveMatchPointView.as_view(), name="live-match-point"),

    path("competitions/<int:competition_id>/managers/", CompetitionManagerListCreateView.as_view(), name="competition-engine-managers"),
    path("competitions/<int:competition_id>/divisions/", DivisionListCreateView.as_view(), name="competition-divisions"),
    path("competitions/<int:competition_id>/courts/", CourtListCreateView.as_view(), name="competition-courts"),
    path("competitions/<int:competition_id>/events/", CompetitionEventListView.as_view(), name="competition-events"),
    path("divisions/<uuid:division_id>/", DivisionDetailView.as_view(), name="competition-division-detail"),
    path("divisions/<uuid:division_id>/generate-draw/", DrawGenerateView.as_view(), name="competition-generate-draw"),
    path("divisions/<uuid:division_id>/draw/", DivisionDrawView.as_view(), name="competition-division-draw"),
    path("divisions/<uuid:division_id>/standings/", StandingsView.as_view(), name="competition-division-standings"),
    path("matches/", MatchListView.as_view(), name="competition-engine-matches"),
    path("matches/<uuid:match_id>/result/", RecordResultView.as_view(), name="competition-record-result"),
    path("matches/<uuid:match_id>/schedule/", ScheduleMatchView.as_view(), name="competition-schedule-match"),
]
