from django.urls import path
from .views import (PlayerProfileView, SeasonListView, CompetitionListCreateView,
                    CompetitionEntryListCreateView, MatchListView,
                    TrainingSessionListCreateView, TrainingAttendanceListCreateView)

urlpatterns = [
    path("profile/", PlayerProfileView.as_view(), name="player-profile"),
    path("seasons/", SeasonListView.as_view(), name="season-list"),
    path("competitions/", CompetitionListCreateView.as_view(), name="competition-list-create"),
    path("competition-entries/", CompetitionEntryListCreateView.as_view(), name="competition-entry-list-create"),
    path("matches/", MatchListView.as_view(), name="match-list"),
    path("training-sessions/", TrainingSessionListCreateView.as_view(), name="training-session-list-create"),
    path("training-attendance/", TrainingAttendanceListCreateView.as_view(), name="training-attendance-list-create"),
]
