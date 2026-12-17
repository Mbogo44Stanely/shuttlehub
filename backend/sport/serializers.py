from rest_framework import serializers
from .models import PlayerProfile, Season, Competition, CompetitionEntry, Match, TrainingSession, TrainingAttendance

class PlayerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlayerProfile
        exclude = ["user"]

class SeasonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Season
        fields = "__all__"
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        starts_on = attrs.get("starts_on", getattr(self.instance, "starts_on", None))
        ends_on = attrs.get("ends_on", getattr(self.instance, "ends_on", None))

        if starts_on and ends_on and ends_on < starts_on:
            raise serializers.ValidationError({
                "ends_on": "Season end date cannot be before its start date."
            })

        return attrs

class CompetitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Competition
        fields = "__all__"
        read_only_fields = ["created_by"]

class CompetitionEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionEntry
        fields = "__all__"
        read_only_fields = ["player", "entry_status"]

class MatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Match
        fields = "__all__"
        read_only_fields = ["recorded_by"]

class TrainingSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrainingSession
        fields = "__all__"
        read_only_fields = ["created_by"]

class TrainingAttendanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrainingAttendance
        fields = "__all__"
        read_only_fields = ["marked_by"]
