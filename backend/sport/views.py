from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from .models import PlayerProfile, Season, Competition, CompetitionEntry, Match, TrainingSession, TrainingAttendance
from .serializers import *

class PlayerProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = PlayerProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_object(self):
        profile, _ = PlayerProfile.objects.get_or_create(user=self.request.user)
        return profile

class SeasonListView(generics.ListCreateAPIView):
    queryset = Season.objects.all()
    serializer_class = SeasonSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]

class CompetitionListCreateView(generics.ListCreateAPIView):
    queryset = Competition.objects.select_related("season").all()
    serializer_class = CompetitionSerializer
    permission_classes = [permissions.IsAuthenticated]
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

class CompetitionEntryListCreateView(generics.ListCreateAPIView):
    serializer_class = CompetitionEntrySerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return CompetitionEntry.objects.filter(player=self.request.user)
    def perform_create(self, serializer):
        serializer.save(player=self.request.user)

class MatchListView(generics.ListAPIView):
    serializer_class = MatchSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Match.objects.filter(competition__status__in=["REGISTRATION", "ONGOING", "COMPLETED"])

class TrainingSessionListCreateView(generics.ListCreateAPIView):
    queryset = TrainingSession.objects.all()
    serializer_class = TrainingSessionSerializer
    permission_classes = [permissions.IsAuthenticated]
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

class TrainingAttendanceListCreateView(generics.ListCreateAPIView):
    serializer_class = TrainingAttendanceSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return TrainingAttendance.objects.filter(player=self.request.user)
    def perform_create(self, serializer):
        serializer.save(player=self.request.user)
