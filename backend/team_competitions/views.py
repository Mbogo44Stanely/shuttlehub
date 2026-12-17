from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
from .models import CampusTeam, TeamRosterMember, CompetitionPool, PoolTeam, TeamTie, TeamTieMatch
from .serializers import (CampusTeamSerializer, TeamRosterMemberSerializer,
    CompetitionPoolSerializer, PoolTeamSerializer, TeamTieSerializer, TeamTieMatchSerializer)
from sport.models import Competition
from competition_engine.models import CompetitionManager
from .services import record_team_tie_match_result

def can_manage(user, competition, capability="can_manage_draws"):
    if user.is_staff or user.is_superuser:
        return True

    allowed = {"can_manage_draws", "can_record_results", "can_schedule"}
    if capability not in allowed:
        return False

    return CompetitionManager.objects.filter(
        competition=competition,
        user=user,
        **{capability: True}
    ).exists()

class CompetitionScopedCreateMixin:
    permission_classes = [permissions.IsAuthenticated]
    def check_manager(self, competition):
        if not can_manage(self.request.user, competition):
            raise PermissionDenied("You are not authorised to manage this competition.")

class CampusTeamListCreateView(generics.ListCreateAPIView):
    serializer_class = CampusTeamSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return CampusTeam.objects.filter(competition_id=self.kwargs["competition_id"]).select_related("university")
    def perform_create(self, serializer):
        competition = get_object_or_404(Competition, pk=self.kwargs["competition_id"])
        if not can_manage(self.request.user, competition):
            raise PermissionDenied("You are not authorised to manage this competition.")
        serializer.save(competition=competition)

class RosterListCreateView(generics.ListCreateAPIView):
    serializer_class = TeamRosterMemberSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return TeamRosterMember.objects.filter(team_id=self.kwargs["team_id"]).select_related("player")
    def perform_create(self, serializer):
        team = get_object_or_404(CampusTeam, pk=self.kwargs["team_id"])
        if not can_manage(self.request.user, team.competition):
            raise PermissionDenied("You are not authorised to manage this roster.")
        serializer.save(team=team)

class PoolListCreateView(generics.ListCreateAPIView):
    serializer_class = CompetitionPoolSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return CompetitionPool.objects.filter(competition_id=self.kwargs["competition_id"])
    def perform_create(self, serializer):
        competition = get_object_or_404(Competition, pk=self.kwargs["competition_id"])
        if not can_manage(self.request.user, competition):
            raise PermissionDenied("You are not authorised to manage pools.")
        serializer.save(competition=competition)

class PoolTeamListCreateView(generics.ListCreateAPIView):
    serializer_class = PoolTeamSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return PoolTeam.objects.filter(pool_id=self.kwargs["pool_id"]).select_related("team")
    def perform_create(self, serializer):
        pool = get_object_or_404(CompetitionPool, pk=self.kwargs["pool_id"])
        if not can_manage(self.request.user, pool.competition):
            raise PermissionDenied("You are not authorised to allocate pool teams.")
        serializer.save(pool=pool)

class TeamTieListCreateView(generics.ListCreateAPIView):
    serializer_class = TeamTieSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return TeamTie.objects.filter(competition_id=self.kwargs["competition_id"]).prefetch_related("matches")
    def perform_create(self, serializer):
        competition = get_object_or_404(Competition, pk=self.kwargs["competition_id"])
        if not can_manage(self.request.user, competition):
            raise PermissionDenied("You are not authorised to create team ties.")
        serializer.save(competition=competition)

class TeamTieMatchListCreateView(generics.ListCreateAPIView):
    serializer_class = TeamTieMatchSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return TeamTieMatch.objects.filter(tie_id=self.kwargs["tie_id"])
    def perform_create(self, serializer):
        tie = get_object_or_404(TeamTie, pk=self.kwargs["tie_id"])
        if not can_manage(self.request.user, tie.competition):
            raise PermissionDenied("You are not authorised to configure tie matches.")
        serializer.save(tie=tie)

class TeamTieMatchResultView(generics.UpdateAPIView):
    serializer_class = TeamTieMatchSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["post", "head", "options"]

    def get_object(self):
        return get_object_or_404(
            TeamTieMatch,
            pk=self.kwargs["match_id"],
        )

    def post(self, request, *args, **kwargs):
        match = self.get_object()

        if not can_manage(
            request.user,
            match.tie.competition,
            "can_record_results",
        ):
            raise PermissionDenied(
                "You do not have permission to record competition results."
            )

        winner_side = request.data.get("winner_side")
        score_summary = request.data.get("score_summary", "")
        walkover = request.data.get("walkover", False)

        if not isinstance(walkover, bool):
            raise ValidationError({
                "walkover": "This field must be true or false."
            })

        try:
            updated = record_team_tie_match_result(
                match=match,
                winner_side=winner_side,
                score_summary=score_summary,
                actor=request.user,
                walkover=walkover,
            )
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", None) or exc.messages
            raise ValidationError(detail)

        return Response(TeamTieMatchSerializer(updated).data)


from rest_framework.views import APIView
from .models import CampusTournamentConfig
from .serializers import CampusTournamentConfigSerializer
from .tournament_services import get_campus_seeds, generate_campus_pools


class CampusTournamentConfigView(generics.ListCreateAPIView):
    serializer_class = CampusTournamentConfigSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CampusTournamentConfig.objects.filter(
            competition_id=self.kwargs["competition_id"]
        ).select_related("competition", "previous_config")

    def perform_create(self, serializer):
        competition = get_object_or_404(
            Competition,
            pk=self.kwargs["competition_id"],
        )

        if not can_manage(self.request.user, competition):
            raise PermissionDenied(
                "You are not authorised to configure this tournament."
            )

        serializer.save(
            competition=competition,
            created_by=self.request.user,
        )


class CampusSeedPreviewView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, competition_id):
        competition = get_object_or_404(Competition, pk=competition_id)

        if not can_manage(request.user, competition):
            raise PermissionDenied(
                "You are not authorised to view tournament seeding."
            )

        config = get_object_or_404(
            CampusTournamentConfig,
            competition=competition,
        )

        return Response({
            "competition": competition.name,
            "gender": config.gender,
            "leg": config.leg,
            "academic_year": config.academic_year,
            "seeds": get_campus_seeds(config),
        })


class GenerateCampusPoolsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, competition_id):
        competition = get_object_or_404(Competition, pk=competition_id)

        if not can_manage(request.user, competition):
            raise PermissionDenied(
                "You are not authorised to generate tournament pools."
            )

        config = get_object_or_404(
            CampusTournamentConfig,
            competition=competition,
        )

        try:
            result = generate_campus_pools(config, actor=request.user)
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", None) or exc.messages
            raise ValidationError(detail)

        return Response(result, status=201)


from .qualification_services import (
    get_competition_pool_tables,
    generate_knockout_qualification,
    create_campus_ranking_snapshots,
)


class CampusPoolStandingsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, competition_id):
        competition = get_object_or_404(Competition, pk=competition_id)

        if not can_manage(request.user, competition):
            raise PermissionDenied("You are not authorised to view these standings.")

        return Response({
            "competition": competition.name,
            "pools": get_competition_pool_tables(competition),
        })


class GenerateKnockoutQualificationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, competition_id):
        competition = get_object_or_404(Competition, pk=competition_id)

        if not can_manage(request.user, competition):
            raise PermissionDenied("You are not authorised to generate qualification.")

        config = get_object_or_404(
            CampusTournamentConfig,
            competition=competition,
        )

        try:
            result = generate_knockout_qualification(config)
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", None) or exc.messages
            raise ValidationError(detail)

        return Response(result, status=201)


class CampusRankingSnapshotView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, competition_id):
        competition = get_object_or_404(Competition, pk=competition_id)

        if not can_manage(request.user, competition):
            raise PermissionDenied("You are not authorised to view campus rankings.")

        config = get_object_or_404(
            CampusTournamentConfig,
            competition=competition,
        )

        rows = config.ranking_snapshots.select_related(
            "team", "team__university"
        ).order_by("position")

        return Response([
            {
                "position": row.position,
                "team": row.team.name,
                "university": row.team.university.name,
                "placement_points": row.placement_points,
                "ties_played": row.ties_played,
                "tie_wins": row.tie_wins,
                "tie_losses": row.tie_losses,
                "matches_won": row.matches_won,
                "matches_lost": row.matches_lost,
                "games_for": row.games_for,
                "games_against": row.games_against,
                "points_for": row.points_for,
                "points_against": row.points_against,
            }
            for row in rows
        ])

    def post(self, request, competition_id):
        competition = get_object_or_404(Competition, pk=competition_id)

        if not can_manage(request.user, competition):
            raise PermissionDenied("You are not authorised to publish campus rankings.")

        config = get_object_or_404(
            CampusTournamentConfig,
            competition=competition,
        )

        try:
            result = create_campus_ranking_snapshots(config)
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", None) or exc.messages
            raise ValidationError(detail)

        return Response(result, status=201)


# PHASE_6A_PLAYER_RANKING_API

from django.db.models import Q as RankingQ
from django.shortcuts import get_object_or_404 as ranking_get_object
from rest_framework.permissions import IsAuthenticated as RankingAuthenticated
from rest_framework.response import Response as RankingResponse
from rest_framework.views import APIView as RankingAPIView

from sport.models import Competition as RankingCompetition
from competition_engine.models import CompetitionManager as RankingCompetitionManager
from .models import PlayerRankingConfig as RankingConfig
from .models import default_player_ranking_weights as ranking_default_weights
from .player_ranking_services import rebuild_player_rankings


class PlayerRankingsView(RankingAPIView):
    permission_classes = [RankingAuthenticated]

    def get(self, request, competition_id):
        competition = ranking_get_object(
            RankingCompetition, pk=competition_id
        )
        config, _ = RankingConfig.objects.get_or_create(
            competition=competition,
            defaults={"weights": ranking_default_weights()},
        )

        rankings = (
            competition.player_ranking_snapshots
            .select_related("player")
            .order_by("position")
        )

        return RankingResponse({
            "competition_id": competition.pk,
            "weights": config.weights,
            "rankings": [
                {
                    "position": item.position,
                    "player_id": str(item.player_id),
                    "player": item.player.get_full_name() or item.player.email,
                    "matches_played": item.matches_played,
                    "matches_won": item.matches_won,
                    "matches_lost": item.matches_lost,
                    "games_won": item.games_won,
                    "games_lost": item.games_lost,
                    "points_scored": item.points_scored,
                    "points_conceded": item.points_conceded,
                    "win_percentage": str(item.win_percentage),
                    "ranking_score": str(item.ranking_score),
                }
                for item in rankings
            ],
        })

    def post(self, request, competition_id):
        competition = ranking_get_object(
            RankingCompetition, pk=competition_id
        )

        allowed = (
            request.user.is_staff
            or request.user.is_superuser
            or RankingCompetitionManager.objects.filter(
                competition=competition,
                user=request.user,
            ).filter(
                RankingQ(can_manage_draws=True)
                | RankingQ(can_record_results=True)
            ).exists()
        )

        if not allowed:
            return RankingResponse(
                {"detail": "You do not have permission to rebuild these rankings."},
                status=403,
            )

        config, _ = RankingConfig.objects.get_or_create(
            competition=competition,
            defaults={"weights": ranking_default_weights()},
        )

        if "weights" in request.data:
            config.weights = request.data["weights"]
            config.save()

        rankings = rebuild_player_rankings(competition, actor=request.user)

        return RankingResponse({
            "detail": "Player rankings rebuilt successfully.",
            "count": len(rankings),
            "weights": config.weights,
        })


class KnockoutBracketView(APIView):
    """
    Read-only view of generated knockout rounds for one competition.
    """

    permission_classes = [permissions.IsAuthenticated]

    ROUND_LABELS = {
        1: "Quarter-finals",
        2: "Semi-finals",
        3: "Final",
    }

    def get(self, request, competition_id):
        competition = get_object_or_404(
            Competition,
            pk=competition_id,
        )

        if not can_manage(request.user, competition):
            raise PermissionDenied(
                "You are not authorised to view this knockout bracket."
            )

        ties = list(
            TeamTie.objects.filter(
                competition=competition,
                knockout_round__isnull=False,
            )
            .select_related(
                "team_a",
                "team_a__university",
                "team_b",
                "team_b__university",
                "winner",
                "pool",
            )
            .prefetch_related("matches")
            .order_by("knockout_round", "bracket_position")
        )

        grouped = {}
        for tie in ties:
            grouped.setdefault(tie.knockout_round, []).append(tie)

        rounds = []
        for round_number in sorted(grouped):
            round_ties = grouped[round_number]
            rounds.append({
                "round": round_number,
                "label": self.ROUND_LABELS.get(
                    round_number,
                    f"Round {round_number}",
                ),
                "total_ties": len(round_ties),
                "completed_ties": sum(
                    1 for tie in round_ties
                    if tie.status == TeamTie.Status.COMPLETED
                ),
                "ties": TeamTieSerializer(
                    round_ties,
                    many=True,
                    context={"request": request},
                ).data,
            })

        return Response({
            "competition_id": competition.pk,
            "competition": competition.name,
            "bracket_available": bool(ties),
            "total_rounds": len(rounds),
            "rounds": rounds,
        })
