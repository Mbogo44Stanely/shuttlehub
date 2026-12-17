import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class CampusTeam(models.Model):
    class Gender(models.TextChoices):
        MEN = "MEN", "Men"
        LADIES = "LADIES", "Ladies"
        OPEN = "OPEN", "Open"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    competition = models.ForeignKey("sport.Competition", on_delete=models.CASCADE, related_name="campus_teams")
    university = models.ForeignKey("organisations.Organisation", on_delete=models.PROTECT, related_name="competition_teams")
    name = models.CharField(max_length=140)
    gender = models.CharField(max_length=10, choices=Gender.choices, default=Gender.OPEN)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["university__name", "gender"]
        constraints = [
            models.UniqueConstraint(fields=["competition", "university", "gender"], name="uniq_campus_team_comp_univ_gender"),
        ]

    def clean(self):
        if self.university_id and self.university.organisation_type != "UNIVERSITY":
            raise ValidationError({"university": "A campus team must belong to a UNIVERSITY organisation."})

    def __str__(self):
        return f"{self.university.name} {self.get_gender_display()}"


class TeamRosterMember(models.Model):
    class Role(models.TextChoices):
        PLAYER = "PLAYER", "Player"
        CAPTAIN = "CAPTAIN", "Captain"
        COACH = "COACH", "Coach"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    team = models.ForeignKey(CampusTeam, on_delete=models.CASCADE, related_name="roster")
    player = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="campus_team_roster_entries")
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.PLAYER)
    is_active = models.BooleanField(default=True)
    jersey_number = models.PositiveSmallIntegerField(null=True, blank=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["role", "player__email"]
        constraints = [
            models.UniqueConstraint(fields=["team", "player"], name="uniq_player_per_campus_team"),
            models.UniqueConstraint(fields=["team", "jersey_number"], condition=Q(jersey_number__isnull=False), name="uniq_team_jersey_number"),
        ]

    def __str__(self):
        return f"{self.player} ({self.team})"


class CompetitionPool(models.Model):
    class Stage(models.TextChoices):
        GROUP = "GROUP", "Group stage"
        QUALIFICATION = "QUALIFICATION", "Qualification pool"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    competition = models.ForeignKey("sport.Competition", on_delete=models.CASCADE, related_name="team_pools")
    name = models.CharField(max_length=80)
    code = models.CharField(max_length=12)
    stage = models.CharField(max_length=16, choices=Stage.choices, default=Stage.GROUP)
    sort_order = models.PositiveSmallIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(fields=["competition", "code"], name="uniq_pool_code_per_competition"),
        ]

    def __str__(self):
        return f"{self.competition.name}: {self.name}"


class PoolTeam(models.Model):
    pool = models.ForeignKey(CompetitionPool, on_delete=models.CASCADE, related_name="entries")
    team = models.ForeignKey(CampusTeam, on_delete=models.CASCADE, related_name="pool_entries")
    seed = models.PositiveSmallIntegerField(null=True, blank=True)
    pool_position = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["seed", "team__name"]
        constraints = [
            models.UniqueConstraint(fields=["pool", "team"], name="uniq_team_per_pool"),
            models.UniqueConstraint(fields=["pool", "seed"], condition=Q(seed__isnull=False), name="uniq_seed_per_pool"),
        ]

    def clean(self):
        if self.pool_id and self.team_id and self.pool.competition_id != self.team.competition_id:
            raise ValidationError("Pool and campus team must belong to the same competition.")


class TeamTie(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SCHEDULED = "SCHEDULED", "Scheduled"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    competition = models.ForeignKey("sport.Competition", on_delete=models.CASCADE, related_name="team_ties")
    pool = models.ForeignKey(CompetitionPool, on_delete=models.SET_NULL, null=True, blank=True, related_name="ties")
    stage_name = models.CharField(max_length=80, blank=True, help_text="e.g. Pool A, Semi-final, Final")
    knockout_round = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="1=Quarter-finals, 2=Semi-finals, 3=Final. Null for pool ties.",
    )
    bracket_position = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Stable position of this tie within its knockout round.",
    )
    team_a = models.ForeignKey(CampusTeam, on_delete=models.PROTECT, related_name="ties_as_a")
    team_b = models.ForeignKey(CampusTeam, on_delete=models.PROTECT, related_name="ties_as_b")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    winner = models.ForeignKey(CampusTeam, on_delete=models.PROTECT, null=True, blank=True, related_name="ties_won")
    wins_a = models.PositiveSmallIntegerField(default=0)
    wins_b = models.PositiveSmallIntegerField(default=0)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    court_name = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_at", "created_at"]
        constraints = [
            models.CheckConstraint(condition=~Q(team_a=models.F("team_b")), name="team_tie_teams_must_differ"),
            models.UniqueConstraint(
                fields=["competition", "knockout_round", "bracket_position"],
                condition=Q(
                    knockout_round__isnull=False,
                    bracket_position__isnull=False,
                ),
                name="uniq_knockout_bracket_slot",
            ),
        ]

    def clean(self):
        if self.team_a_id and self.team_b_id:
            if self.team_a.competition_id != self.competition_id or self.team_b.competition_id != self.competition_id:
                raise ValidationError("Both teams must belong to this competition.")
        if self.pool_id and self.pool.competition_id != self.competition_id:
            raise ValidationError({"pool": "Pool must belong to this competition."})

    def refresh_result(self, save=True):
        counted_statuses = [
            TeamTieMatch.Status.COMPLETED,
            TeamTieMatch.Status.WALKOVER,
        ]
        counted = list(
            self.matches.filter(status__in=counted_statuses)
        )

        self.wins_a = sum(
            1 for match in counted if match.winner_side == "A"
        )
        self.wins_b = sum(
            1 for match in counted if match.winner_side == "B"
        )

        # A cancelled tie must never reopen or acquire a winner
        # when existing match results are recalculated.
        if self.status == self.Status.CANCELLED:
            self.winner = None
        elif self.wins_a >= 2:
            self.winner = self.team_a
            self.status = self.Status.COMPLETED
        elif self.wins_b >= 2:
            self.winner = self.team_b
            self.status = self.Status.COMPLETED
        elif counted:
            self.winner = None
            self.status = self.Status.IN_PROGRESS
        else:
            self.winner = None

        if save:
            self.save(
                update_fields=["wins_a", "wins_b", "winner", "status"]
            )

        return self


class TeamTieMatch(models.Model):
    class Type(models.TextChoices):
        SINGLES_1 = "SINGLES_1", "Singles 1"
        SINGLES_2 = "SINGLES_2", "Singles 2"
        DOUBLES = "DOUBLES", "Doubles"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        WALKOVER = "WALKOVER", "Walkover"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tie = models.ForeignKey(TeamTie, on_delete=models.CASCADE, related_name="matches")
    order = models.PositiveSmallIntegerField()
    match_type = models.CharField(max_length=12, choices=Type.choices)
    player_a1 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="team_tie_a1")
    player_a2 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="team_tie_a2")
    player_b1 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="team_tie_b1")
    player_b2 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="team_tie_b2")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    winner_side = models.CharField(max_length=1, choices=[("A", "Team A"), ("B", "Team B")], blank=True)
    score_summary = models.CharField(max_length=160, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(fields=["tie", "order"], name="uniq_team_tie_match_order"),
        ]

    def clean(self):
        if not self.tie_id:
            return

        expected_order = {
            self.Type.SINGLES_1: 1,
            self.Type.SINGLES_2: 2,
            self.Type.DOUBLES: 3,
        }
        if self.match_type in expected_order and self.order != expected_order[self.match_type]:
            raise ValidationError({
                "order": f"{self.get_match_type_display()} must be match {expected_order[self.match_type]}."
            })

        other_matches = self.tie.matches.exclude(pk=self.pk)

        if other_matches.filter(match_type=self.match_type).exists():
            raise ValidationError("A tie can contain only one match of each type.")

        singles_1 = other_matches.filter(match_type=self.Type.SINGLES_1).first()
        singles_2 = other_matches.filter(match_type=self.Type.SINGLES_2).first()

        if self.match_type == self.Type.SINGLES_2:
            if not singles_1:
                raise ValidationError("Singles 1 must be configured before Singles 2.")
            if (
                self.player_a1_id == singles_1.player_a1_id
                or self.player_b1_id == singles_1.player_b1_id
            ):
                raise ValidationError("Singles 1 and Singles 2 must use different players.")

        if self.match_type == self.Type.DOUBLES and (not singles_1 or not singles_2):
            raise ValidationError("Both singles line-ups must be configured before doubles.")

        a_roster = set(self.tie.team_a.roster.filter(is_active=True).values_list("player_id", flat=True))
        b_roster = set(self.tie.team_b.roster.filter(is_active=True).values_list("player_id", flat=True))
        a_players = [self.player_a1_id] + ([self.player_a2_id] if self.player_a2_id else [])
        b_players = [self.player_b1_id] + ([self.player_b2_id] if self.player_b2_id else [])
        if self.match_type == self.Type.DOUBLES:
            if not self.player_a2_id or not self.player_b2_id:
                raise ValidationError("Doubles requires two players from each campus team.")
            if len(set(a_players)) != 2 or len(set(b_players)) != 2:
                raise ValidationError("A doubles pair must contain two different players.")
        else:
            if self.player_a2_id or self.player_b2_id:
                raise ValidationError("Singles accepts exactly one player per side.")
        if not set(a_players).issubset(a_roster):
            raise ValidationError({"player_a1": "Team A selections must be active roster members."})
        if not set(b_players).issubset(b_roster):
            raise ValidationError({"player_b1": "Team B selections must be active roster members."})

        if self.match_type == self.Type.DOUBLES:
            singles = self.tie.matches.exclude(pk=self.pk).filter(
                match_type__in=[self.Type.SINGLES_1, self.Type.SINGLES_2]
            )
            singles_a = set(singles.values_list("player_a1_id", flat=True))
            singles_b = set(singles.values_list("player_b1_id", flat=True))
            if set(a_players) == singles_a and len(singles_a) == 2:
                raise ValidationError("The two singles players cannot form the doubles pair together.")
            if set(b_players) == singles_b and len(singles_b) == 2:
                raise ValidationError("The two singles players cannot form the doubles pair together.")
            if (set(a_players) & singles_a or set(b_players) & singles_b):
                if len(set(a_players) | singles_a) < 3 or len(set(b_players) | singles_b) < 3:
                    raise ValidationError("Using a singles player again requires at least a third distinct player in that team tie.")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)



# PHASE_5A_TOURNAMENT_CONFIGURATION_AND_RANKINGS

def default_placement_points():
    """
    Provisional testing allocation only.
    Administrators can change this for each tournament.
    """
    return {
        "1": 3,
        "2": 2,
        "3": 1,
    }


def default_campus_tie_breakers():
    return [
        "tie_wins",
        "head_to_head",
        "tie_difference",
    ]


def default_pool_rules():
    return {
        "allocation_profile": "KUSF",
        "manager_confirmation_required": True,
    }


class CampusTournamentConfig(models.Model):
    """
    Configuration for one campus-team tournament.

    Each existing sport.Competition receives one configuration.
    Men's, Ladies' and other tournament categories remain independent.
    """

    class Gender(models.TextChoices):
        MEN = "MEN", "Men"
        LADIES = "LADIES", "Ladies"
        OPEN = "OPEN", "Open"

    class Leg(models.TextChoices):
        LEG_A = "LEG_A", "Leg A"
        LEG_B = "LEG_B", "Leg B"

    competition = models.OneToOneField(
        "sport.Competition",
        on_delete=models.CASCADE,
        related_name="campus_tournament_config",
    )

    gender = models.CharField(
        max_length=12,
        choices=Gender.choices,
    )

    leg = models.CharField(
        max_length=8,
        choices=Leg.choices,
    )

    academic_year = models.CharField(
        max_length=20,
        help_text="Academic year, for example 2026/2027.",
    )

    previous_config = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="successor_configs",
        help_text="Previous tournament used as a source for campus seeding.",
    )

    placement_points = models.JSONField(
        default=default_placement_points,
        help_text="Editable placement points keyed by finishing position.",
    )

    tie_breakers = models.JSONField(
        default=default_campus_tie_breakers,
        help_text="Ordered campus standings tie-breaker rules.",
    )

    pool_rules = models.JSONField(
        default=default_pool_rules,
        help_text="Tournament-specific pool and qualification settings.",
    )

    seeding_locked = models.BooleanField(default=False)
    pools_generated = models.BooleanField(default=False)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="campus_tournament_configs_created",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["competition__starts_at"]
        indexes = [
            models.Index(fields=["gender", "leg", "academic_year"]),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        errors = {}

        if self.previous_config_id:
            previous = self.previous_config

            if previous.pk == self.pk:
                errors["previous_config"] = (
                    "A tournament cannot use itself as its previous tournament."
                )

            elif previous.gender != self.gender:
                errors["previous_config"] = (
                    "The previous tournament must have the same gender category."
                )

            elif self.competition_id and previous.competition_id:
                current_competition = self.competition
                previous_competition = previous.competition

                if previous_competition.ends_at >= current_competition.starts_at:
                    errors["previous_config"] = (
                        "The previous tournament must finish before this tournament starts."
                    )

        if not isinstance(self.placement_points, dict):
            errors["placement_points"] = (
                "Placement points must be a JSON object."
            )
        else:
            for position, points in self.placement_points.items():
                try:
                    parsed_position = int(position)
                except (TypeError, ValueError):
                    errors["placement_points"] = (
                        "Placement point keys must be finishing positions."
                    )
                    break

                if parsed_position < 1:
                    errors["placement_points"] = (
                        "Finishing positions must be positive."
                    )
                    break

                if isinstance(points, bool) or not isinstance(points, int) or points < 0:
                    errors["placement_points"] = (
                        "Placement points must be non-negative whole numbers."
                    )
                    break

        allowed_breakers = {
            "tie_wins",
            "head_to_head",
            "tie_difference",
            "match_difference",
            "points_difference",
        }

        if (
            not isinstance(self.tie_breakers, list)
            or not all(
                isinstance(item, str) and item in allowed_breakers
                for item in self.tie_breakers
            )
        ):
            errors["tie_breakers"] = (
                "One or more campus tie-breaker rules are invalid."
            )

        if not isinstance(self.pool_rules, dict):
            errors["pool_rules"] = (
                "Pool rules must be a JSON object."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.competition.name} - "
            f"{self.get_gender_display()} - "
            f"{self.get_leg_display()} ({self.academic_year})"
        )


class CampusRankingSnapshot(models.Model):
    """
    Historical campus ranking for a completed tournament.

    These records are used for future campus seeding.
    They do not create or modify individual player rankings.
    """

    config = models.ForeignKey(
        CampusTournamentConfig,
        on_delete=models.CASCADE,
        related_name="ranking_snapshots",
    )

    team = models.ForeignKey(
        "team_competitions.CampusTeam",
        on_delete=models.PROTECT,
        related_name="ranking_snapshots",
    )

    position = models.PositiveIntegerField()

    placement_points = models.PositiveIntegerField(default=0)

    ties_played = models.PositiveIntegerField(default=0)
    tie_wins = models.PositiveIntegerField(default=0)
    tie_losses = models.PositiveIntegerField(default=0)

    matches_won = models.PositiveIntegerField(default=0)
    matches_lost = models.PositiveIntegerField(default=0)

    games_for = models.PositiveIntegerField(default=0)
    games_against = models.PositiveIntegerField(default=0)

    points_for = models.PositiveIntegerField(default=0)
    points_against = models.PositiveIntegerField(default=0)

    snapshot_created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "team__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["config", "team"],
                name="uniq_campus_ranking_config_team",
            ),
            models.UniqueConstraint(
                fields=["config", "position"],
                name="uniq_campus_ranking_config_position",
            ),
        ]
        indexes = [
            models.Index(fields=["config", "position"]),
            models.Index(fields=["team", "snapshot_created_at"]),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        errors = {}

        if self.config_id and self.team_id:
            if self.config.competition_id != self.team.competition_id:
                errors["team"] = (
                    "The ranked campus team must belong to the configured competition."
                )

            if (
                self.config.gender != "OPEN"
                and self.team.gender not in (self.config.gender, "OPEN")
            ):
                errors["team"] = (
                    "The campus team's gender category does not match the tournament."
                )

        if self.tie_wins + self.tie_losses > self.ties_played:
            errors["ties_played"] = (
                "Tie wins and losses cannot exceed ties played."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def tie_difference(self):
        return self.tie_wins - self.tie_losses

    @property
    def match_difference(self):
        return self.matches_won - self.matches_lost

    @property
    def points_difference(self):
        return self.points_for - self.points_against

    def __str__(self):
        return (
            f"{self.team.name} - "
            f"Position {self.position} "
            f"({self.config.competition.name})"
        )


# PHASE_6A_PLAYER_RANKINGS

from django.conf import settings as ranking_settings
from django.db import models as ranking_models


def default_player_ranking_weights():
    return {
        "match_win": 5.0,
        "match_played": 1.0,
        "game_difference": 0.25,
        "point_difference": 0.05,
        "win_percentage": 10.0,
    }


class PlayerRankingConfig(ranking_models.Model):
    competition = ranking_models.OneToOneField(
        "sport.Competition",
        on_delete=ranking_models.CASCADE,
        related_name="player_ranking_config",
    )
    weights = ranking_models.JSONField(default=default_player_ranking_weights)
    updated_at = ranking_models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()
        if not isinstance(self.weights, dict):
            raise ValidationError({"weights": "Ranking weights must be an object."})

        allowed = set(default_player_ranking_weights())
        if set(self.weights) != allowed:
            raise ValidationError({
                "weights": f"Provide exactly these ranking weights: {', '.join(sorted(allowed))}."
            })

        for key, value in self.weights.items():
            try:
                number = float(value)
            except (TypeError, ValueError):
                raise ValidationError({"weights": f"{key} must be numeric."})
            if number < 0:
                raise ValidationError({"weights": f"{key} cannot be negative."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Player ranking rules: {self.competition}"


class PlayerRankingSnapshot(ranking_models.Model):
    competition = ranking_models.ForeignKey(
        "sport.Competition",
        on_delete=ranking_models.CASCADE,
        related_name="player_ranking_snapshots",
    )
    player = ranking_models.ForeignKey(
        ranking_settings.AUTH_USER_MODEL,
        on_delete=ranking_models.PROTECT,
        related_name="badminton_ranking_snapshots",
    )
    position = ranking_models.PositiveIntegerField()
    matches_played = ranking_models.PositiveIntegerField(default=0)
    matches_won = ranking_models.PositiveIntegerField(default=0)
    matches_lost = ranking_models.PositiveIntegerField(default=0)
    games_won = ranking_models.PositiveIntegerField(default=0)
    games_lost = ranking_models.PositiveIntegerField(default=0)
    points_scored = ranking_models.PositiveIntegerField(default=0)
    points_conceded = ranking_models.PositiveIntegerField(default=0)
    win_percentage = ranking_models.DecimalField(
        max_digits=6, decimal_places=2, default=0
    )
    ranking_score = ranking_models.DecimalField(
        max_digits=12, decimal_places=3, default=0
    )
    snapshot_at = ranking_models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position"]
        constraints = [
            ranking_models.UniqueConstraint(
                fields=["competition", "player"],
                name="uniq_player_ranking_per_competition",
            ),
            ranking_models.UniqueConstraint(
                fields=["competition", "position"],
                name="uniq_player_rank_position",
            ),
        ]
        indexes = [
            ranking_models.Index(
                fields=["competition", "position"],
                name="player_rank_comp_pos_idx",
            ),
            ranking_models.Index(
                fields=["player", "snapshot_at"],
                name="player_rank_history_idx",
            ),
        ]

    @property
    def game_difference(self):
        return self.games_won - self.games_lost

    @property
    def point_difference(self):
        return self.points_scored - self.points_conceded

    def __str__(self):
        return f"{self.player} - #{self.position}"
