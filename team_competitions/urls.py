from django.urls import path
from .views import (CampusTeamListCreateView, RosterListCreateView, PoolListCreateView,
    PoolTeamListCreateView, TeamTieListCreateView, TeamTieMatchListCreateView, TeamTieMatchResultView)

urlpatterns = [
    path("competitions/<int:competition_id>/teams/", CampusTeamListCreateView.as_view()),
    path("teams/<uuid:team_id>/roster/", RosterListCreateView.as_view()),
    path("competitions/<int:competition_id>/pools/", PoolListCreateView.as_view()),
    path("pools/<uuid:pool_id>/teams/", PoolTeamListCreateView.as_view()),
    path("competitions/<int:competition_id>/ties/", TeamTieListCreateView.as_view()),
    path("ties/<uuid:tie_id>/matches/", TeamTieMatchListCreateView.as_view()),
    path("tie-matches/<uuid:match_id>/result/", TeamTieMatchResultView.as_view()),
]
