from rest_framework import serializers

from .models import (
    CampusTeam,
    TeamRosterMember,
    CompetitionPool,
    PoolTeam,
    TeamTie,
    TeamTieMatch,
)


class CampusTeamSerializer(serializers.ModelSerializer):
    university_name = serializers.CharField(
        source="university.name",
        read_only=True,
    )

    class Meta:
        model = CampusTeam
        fields = "__all__"
        read_only_fields = ("id", "created_at")

    def validate_university(self, university):
        if university.organisation_type != "UNIVERSITY":
            raise serializers.ValidationError(
                "A campus team must belong to a UNIVERSITY organisation."
            )
        return university


class TeamRosterMemberSerializer(serializers.ModelSerializer):
    player_label = serializers.CharField(
        source="player.email",
        read_only=True,
    )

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

    def validate(self, attrs):
        attrs = super().validate(attrs)
        pool = attrs.get("pool")

        if pool is None:
            view = self.context.get("view")
            pool_id = getattr(view, "kwargs", {}).get("pool_id") if view else None
            if pool_id:
                try:
                    pool = CompetitionPool.objects.get(pk=pool_id)
                except CompetitionPool.DoesNotExist:
                    raise serializers.ValidationError(
                        {"pool": "The selected pool does not exist."}
                    )

        team = attrs.get("team")
        if pool and team and pool.competition_id != team.competition_id:
            raise serializers.ValidationError(
                "Pool and campus team must belong to the same competition."
            )

        return attrs


class TeamTieMatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeamTieMatch
        fields = "__all__"
        # Results can only be recorded through the dedicated result service.
        read_only_fields = (
            "id",
            "status",
            "winner_side",
            "score_summary",
            "completed_at",
        )


class TeamTieSerializer(serializers.ModelSerializer):
    matches = TeamTieMatchSerializer(many=True, read_only=True)
    team_a_name = serializers.CharField(source="team_a.name", read_only=True)
    team_b_name = serializers.CharField(source="team_b.name", read_only=True)

    class Meta:
        model = TeamTie
        fields = "__all__"
        read_only_fields = (
            "id",
            "winner",
            "wins_a",
            "wins_b",
            "created_at",
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)

        team_a = attrs.get("team_a")
        team_b = attrs.get("team_b")
        pool = attrs.get("pool")

        view = self.context.get("view")
        competition_id = (
            getattr(view, "kwargs", {}).get("competition_id")
            if view else None
        )
        competition = attrs.get("competition")

        if competition_id:
            from sport.models import Competition
            competition = Competition.objects.filter(
                pk=competition_id
            ).first()

        if team_a and team_b and team_a.pk == team_b.pk:
            raise serializers.ValidationError(
                "A campus team cannot play against itself."
            )

        if competition:
            if team_a and team_a.competition_id != competition.pk:
                raise serializers.ValidationError(
                    {"team_a": "Team A belongs to another competition."}
                )
            if team_b and team_b.competition_id != competition.pk:
                raise serializers.ValidationError(
                    {"team_b": "Team B belongs to another competition."}
                )
            if pool and pool.competition_id != competition.pk:
                raise serializers.ValidationError(
                    {"pool": "The pool belongs to another competition."}
                )

        return attrs


from .models import CampusTournamentConfig


class CampusTournamentConfigSerializer(serializers.ModelSerializer):
    competition_name = serializers.CharField(
        source="competition.name",
        read_only=True,
    )

    class Meta:
        model = CampusTournamentConfig
        fields = "__all__"
        read_only_fields = (
            "id",
            "competition",
            "created_by",
            "seeding_locked",
            "pools_generated",
            "created_at",
            "updated_at",
        )
