from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied, ValidationError
from sport.models import Competition, CompetitionEntry
from .models import CompetitionManager, CompetitionDivision, EngineMatch, CompetitionCourt, CompetitionEvent
from .serializers import *
from .engine import generate_draw, record_result, round_robin_standings

def can_manage(user, competition):
    return user.is_staff or user.is_superuser or CompetitionManager.objects.filter(competition=competition, user=user).exists()

class CompetitionManagerListCreateView(generics.ListCreateAPIView):
    serializer_class = CompetitionManagerSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return CompetitionManager.objects.filter(competition_id=self.kwargs["competition_id"])
    def perform_create(self, serializer):
        competition = get_object_or_404(Competition, pk=self.kwargs["competition_id"])
        if not (self.request.user.is_staff or self.request.user.is_superuser):
            raise PermissionDenied("Only platform staff can appoint competition managers.")
        serializer.save(competition=competition)

class DivisionListCreateView(generics.ListCreateAPIView):
    serializer_class = CompetitionDivisionSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return CompetitionDivision.objects.filter(competition_id=self.kwargs["competition_id"])
    def perform_create(self, serializer):
        competition = get_object_or_404(Competition, pk=self.kwargs["competition_id"])
        if not can_manage(self.request.user, competition):
            raise PermissionDenied("You are not authorised to manage this competition.")
        serializer.save(competition=competition, created_by=self.request.user)

class DrawGenerateView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, division_id):
        division = get_object_or_404(CompetitionDivision, pk=division_id)
        if not can_manage(request.user, division.competition):
            raise PermissionDenied("You are not authorised to generate this draw.")
        division = generate_draw(division, request.user)
        return Response({"message": "Draw generated.", "division_id": str(division.pk), "status": division.status}, status=status.HTTP_201_CREATED)

class DivisionDetailView(generics.RetrieveAPIView):
    serializer_class = CompetitionDivisionSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = CompetitionDivision.objects.all()

class DivisionDrawView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request, division_id):
        division = get_object_or_404(CompetitionDivision, pk=division_id)
        rounds = []
        for rnd in division.rounds.all():
            rounds.append({"round": CompetitionRoundSerializer(rnd).data, "matches": EngineMatchSerializer(rnd.matches.select_related("participant_a__entry__player", "participant_b__entry__player", "winner__entry__player").prefetch_related("games"), many=True).data})
        return Response({"division": CompetitionDivisionSerializer(division).data, "participants": DrawParticipantSerializer(division.participants.select_related("entry__player", "entry__partner"), many=True).data, "rounds": rounds})

class MatchListView(generics.ListAPIView):
    serializer_class = EngineMatchSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        qs = EngineMatch.objects.select_related("division", "round", "participant_a__entry__player", "participant_a__entry__partner", "participant_b__entry__player", "participant_b__entry__partner", "winner__entry__player").prefetch_related("games")
        if self.request.query_params.get("division"):
            qs = qs.filter(division_id=self.request.query_params["division"])
        if self.request.query_params.get("competition"):
            qs = qs.filter(division__competition_id=self.request.query_params["competition"])
        return qs

class RecordResultView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, match_id):
        match = get_object_or_404(EngineMatch, pk=match_id)
        if not can_manage(request.user, match.division.competition):
            raise PermissionDenied("You are not authorised to record results.")
        result = record_result(match, request.data.get("games"), request.user)
        return Response(EngineMatchSerializer(result).data)

class ScheduleMatchView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def patch(self, request, match_id):
        match = get_object_or_404(EngineMatch, pk=match_id)
        if not can_manage(request.user, match.division.competition):
            raise PermissionDenied("You are not authorised to schedule matches.")
        if match.status in ["COMPLETED", "WALKOVER", "CANCELLED"]:
            raise ValidationError("Closed matches cannot be rescheduled.")
        starts_at = request.data.get("scheduled_at")
        court_name = request.data.get("court_name", "")
        if not starts_at:
            raise ValidationError({"scheduled_at": "This field is required."})
        from django.utils.dateparse import parse_datetime
        dt = parse_datetime(starts_at) if isinstance(starts_at, str) else None
        if dt is None:
            raise ValidationError({"scheduled_at": "Use an ISO-8601 datetime."})
        if timezone.is_naive(dt):
            raise ValidationError({"scheduled_at": "Datetime must include a timezone offset."})
        match.scheduled_at = dt
        match.court_name = str(court_name)[:60]
        if match.participant_a_id and match.participant_b_id:
            match.status = "SCHEDULED"
        match.save(update_fields=["scheduled_at", "court_name", "status"])
        CompetitionEvent.objects.create(competition=match.division.competition, division=match.division, actor=request.user, event_type="MATCH_SCHEDULED", description=f"Scheduled {match.label}.", metadata={"match_id": str(match.pk), "court": match.court_name, "scheduled_at": dt.isoformat()})
        return Response(EngineMatchSerializer(match).data)

class CourtListCreateView(generics.ListCreateAPIView):
    serializer_class = CompetitionCourtSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return CompetitionCourt.objects.filter(competition_id=self.kwargs["competition_id"])
    def perform_create(self, serializer):
        competition = get_object_or_404(Competition, pk=self.kwargs["competition_id"])
        if not can_manage(self.request.user, competition):
            raise PermissionDenied("You are not authorised to manage courts.")
        serializer.save(competition=competition)

class StandingsView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request, division_id):
        division = get_object_or_404(CompetitionDivision, pk=division_id)
        if division.format != "ROUND_ROBIN":
            raise ValidationError("Standings are available for round-robin divisions.")
        rows = round_robin_standings(division)
        payload = []
        for rank, row in enumerate(rows, start=1):
            p = row["participant"]
            payload.append({"rank": rank, "participant_id": p.pk, "name": p.display_name, "played": row["played"], "won": row["won"], "lost": row["lost"], "games_for": row["games_for"], "games_against": row["games_against"], "game_difference": row["games_for"]-row["games_against"], "points_for": row["points_for"], "points_against": row["points_against"], "point_difference": row["points_for"]-row["points_against"]})
        return Response(payload)

class CompetitionEventListView(generics.ListAPIView):
    serializer_class = CompetitionEventSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return CompetitionEvent.objects.filter(competition_id=self.kwargs["competition_id"])


# PHASE 6B: LIVE SCORING API
from .models import LiveMatchState, LiveScoreEvent
from .live_scoring import start_live_match, award_live_point


def can_control_live_score(user, competition):
    if user.is_staff or user.is_superuser:
        return True
    return CompetitionManager.objects.filter(
        competition=competition,
        user=user,
        can_record_results=True,
    ).exists()


def live_state_payload(state):
    match = state.match
    return {
        "match_id": str(match.pk),
        "status": state.status,
        "match_status": match.status,
        "division": match.division.name,
        "match_label": match.label,
        "side_a": match.participant_a.display_name if match.participant_a_id else None,
        "side_b": match.participant_b.display_name if match.participant_b_id else None,
        "current_game": state.current_game,
        "score_a": state.score_a,
        "score_b": state.score_b,
        "games_a": state.games_a,
        "games_b": state.games_b,
        "server_side": state.server_side,
        "completed_games": state.completed_games,
        "version": state.version,
        "updated_at": state.updated_at.isoformat(),
    }


def broadcast_live_state(state):
    """Publish the latest score snapshot to connected spectators."""
    from asgiref.sync import async_to_sync
    from channels.layers import get_channel_layer
    from .consumers import live_group_name

    layer = get_channel_layer()
    if layer is None:
        return

    async_to_sync(layer.group_send)(
        live_group_name(state.match_id),
        {
            "type": "live_score_update",
            "payload": live_state_payload(state),
        },
    )


class LiveMatchStateView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, match_id):
        match = get_object_or_404(
            EngineMatch.objects.select_related(
                "division", "participant_a", "participant_b"
            ),
            pk=match_id,
        )
        state = LiveMatchState.objects.filter(match=match).first()

        if not state:
            return Response({
                "match_id": str(match.pk),
                "status": "NOT_STARTED",
                "match_status": match.status,
            })

        return Response(live_state_payload(state))


class LiveMatchStartView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, match_id):
        match = get_object_or_404(
            EngineMatch.objects.select_related("division"),
            pk=match_id,
        )
        if not can_control_live_score(
            request.user, match.division.competition
        ):
            raise PermissionDenied("You are not authorised to control live scoring.")

        state = start_live_match(match.pk, request.user)
        broadcast_live_state(state)
        return Response(live_state_payload(state))


class LiveMatchPointView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, match_id):
        match = get_object_or_404(
            EngineMatch.objects.select_related("division"),
            pk=match_id,
        )
        if not can_control_live_score(
            request.user, match.division.competition
        ):
            raise PermissionDenied("You are not authorised to control live scoring.")

        state = award_live_point(
            match.pk,
            request.data.get("side"),
            request.user,
        )
        broadcast_live_state(state)
        return Response(live_state_payload(state))
