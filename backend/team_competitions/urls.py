from django.urls import path
from .views import (CampusTeamListCreateView, RosterListCreateView, PoolListCreateView,
    PoolTeamListCreateView, TeamTieListCreateView, TeamTieMatchListCreateView, TeamTieMatchResultView)

from .views import PlayerRankingsView
urlpatterns = [
    path("competitions/<int:competition_id>/teams/", CampusTeamListCreateView.as_view()),
    path("teams/<uuid:team_id>/roster/", RosterListCreateView.as_view()),
    path("competitions/<int:competition_id>/pools/", PoolListCreateView.as_view()),
    path("pools/<uuid:pool_id>/teams/", PoolTeamListCreateView.as_view()),
    path("competitions/<int:competition_id>/ties/", TeamTieListCreateView.as_view()),
    path("ties/<uuid:tie_id>/matches/", TeamTieMatchListCreateView.as_view()),
    path("tie-matches/<uuid:match_id>/result/", TeamTieMatchResultView.as_view()),
]

from .views import (
    CampusTournamentConfigView,
    CampusSeedPreviewView,
    GenerateCampusPoolsView,
)

urlpatterns += [
    path(
        "competitions/<int:competition_id>/tournament-config/",
        CampusTournamentConfigView.as_view(),
    ),
    path(
        "competitions/<int:competition_id>/seed-preview/",
        CampusSeedPreviewView.as_view(),
    ),
    path(
        "competitions/<int:competition_id>/generate-pools/",
        GenerateCampusPoolsView.as_view(),
    ),
]

from .views import (
    CampusPoolStandingsView,
    GenerateKnockoutQualificationView,
    CampusRankingSnapshotView,
)

urlpatterns += [
    path(
        "competitions/<int:competition_id>/pool-standings/",
        CampusPoolStandingsView.as_view(),
    ),
    path(
        "competitions/<int:competition_id>/generate-qualification/",
        GenerateKnockoutQualificationView.as_view(),
    ),
    path(
        "competitions/<int:competition_id>/campus-rankings/",
        CampusRankingSnapshotView.as_view(),
    ),
]

urlpatterns += [
    path(
        "competitions/<int:competition_id>/player-rankings/",
        PlayerRankingsView.as_view(),
        name="player-rankings",
    ),
]



from .views import KnockoutBracketView

urlpatterns += [
    path(
        "competitions/<int:competition_id>/knockout-bracket/",
        KnockoutBracketView.as_view(),
        name="knockout-bracket",
    ),
]
