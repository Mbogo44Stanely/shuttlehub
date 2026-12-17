from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from .models import CampusTeam, TeamRosterMember, CompetitionPool, PoolTeam, TeamTie, TeamTieMatch
from .serializers import (CampusTeamSerializer, TeamRosterMemberSerializer,
    CompetitionPoolSerializer, PoolTeamSerializer, TeamTieSerializer, TeamTieMatchSerializer)
from sport.models import Competition
from competition_engine.models import CompetitionManager
from .services import record_team_tie_match_result

def can_manage(user, competition):
    if user.is_staff or user.is_superuser:
        return True
    return CompetitionManager.objects.filter(competition=competition, user=user).exists()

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
        return get_object_or_404(TeamTieMatch, pk=self.kwargs["match_id"])
    def post(self, request, *args, **kwargs):
        match = self.get_object()
        if not can_manage(request.user, match.tie.competition):
            raise PermissionDenied("You are not authorised to record this result.")
        from rest_framework.exceptions import ValidationError
        try:
            updated = record_team_tie_match_result(match, request.data.get("winner_side"), request.data.get("score_summary", ""))
        except Exception as exc:
            raise ValidationError(str(exc))
        return Response(TeamTieMatchSerializer(updated).data)

from rest_framework.response import Response
