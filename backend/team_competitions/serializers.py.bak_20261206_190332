from rest_framework import serializers
from .models import CampusTeam, TeamRosterMember, CompetitionPool, PoolTeam, TeamTie, TeamTieMatch

class CampusTeamSerializer(serializers.ModelSerializer):
    university_name = serializers.CharField(source="university.name", read_only=True)
    class Meta:
        model = CampusTeam
        fields = "__all__"
        read_only_fields = ("id", "created_at")

class TeamRosterMemberSerializer(serializers.ModelSerializer):
    player_label = serializers.CharField(source="player.email", read_only=True)
    class Meta:
        model = TeamRosterMember
        fields = "__all__"
        read_only_fields = ("id", "added_at")

class CompetitionPoolSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionPool
        fields = "__all__"
        read_only_fields = ("id", "created_at")

class PoolTeamSerializer(serializers.ModelSerializer):
    class Meta:
        model = PoolTeam
        fields = "__all__"

class TeamTieMatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeamTieMatch
        fields = "__all__"
        read_only_fields = ("id", "completed_at")

class TeamTieSerializer(serializers.ModelSerializer):
    matches = TeamTieMatchSerializer(many=True, read_only=True)
    team_a_name = serializers.CharField(source="team_a.name", read_only=True)
    team_b_name = serializers.CharField(source="team_b.name", read_only=True)
    class Meta:
        model = TeamTie
        fields = "__all__"
        read_only_fields = ("id", "winner", "wins_a", "wins_b", "created_at")
