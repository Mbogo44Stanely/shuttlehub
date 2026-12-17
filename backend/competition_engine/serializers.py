from rest_framework import serializers
from .models import (CompetitionManager, CompetitionDivision, DrawParticipant,
                     CompetitionRound, EngineMatch, GameScore, CompetitionCourt, CompetitionEvent)

class CompetitionManagerSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionManager
        fields = "__all__"

class CompetitionDivisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionDivision
        fields = "__all__"
        read_only_fields = ["status", "draw_locked", "created_by"]

class DrawParticipantSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    player = serializers.CharField(source="entry.player", read_only=True)
    partner = serializers.CharField(source="entry.partner", read_only=True)
    class Meta:
        model = DrawParticipant
        fields = ["id", "entry", "player", "partner", "display_name", "seed", "draw_position", "is_eliminated", "final_position"]

class CompetitionRoundSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionRound
        fields = "__all__"

class GameScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = GameScore
        fields = ["game_number", "score_a", "score_b", "winner_side"]

class EngineMatchSerializer(serializers.ModelSerializer):
    participant_a_name = serializers.CharField(source="participant_a.display_name", read_only=True)
    participant_b_name = serializers.CharField(source="participant_b.display_name", read_only=True)
    winner_name = serializers.CharField(source="winner.display_name", read_only=True)
    games = GameScoreSerializer(many=True, read_only=True)
    round_name = serializers.CharField(source="round.name", read_only=True)
    class Meta:
        model = EngineMatch
        fields = ["id", "division", "round", "round_name", "match_number", "participant_a", "participant_a_name", "participant_b", "participant_b_name", "winner", "winner_name", "status", "scheduled_at", "court_name", "umpire_name", "games", "completed_at"]

class CompetitionCourtSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionCourt
        fields = "__all__"

class CompetitionEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionEvent
        fields = "__all__"
