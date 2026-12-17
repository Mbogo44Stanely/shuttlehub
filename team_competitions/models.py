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
        ]

    def clean(self):
        if self.team_a_id and self.team_b_id:
            if self.team_a.competition_id != self.competition_id or self.team_b.competition_id != self.competition_id:
                raise ValidationError("Both teams must belong to this competition.")
        if self.pool_id and self.pool.competition_id != self.competition_id:
            raise ValidationError({"pool": "Pool must belong to this competition."})

    def refresh_result(self, save=True):
        completed = list(self.matches.filter(status=TeamTieMatch.Status.COMPLETED))
        self.wins_a = sum(1 for m in completed if m.winner_side == "A")
        self.wins_b = sum(1 for m in completed if m.winner_side == "B")
        if self.wins_a >= 2:
            self.winner = self.team_a
            self.status = self.Status.COMPLETED
        elif self.wins_b >= 2:
            self.winner = self.team_b
            self.status = self.Status.COMPLETED
        elif len([m for m in completed if m.match_type.startswith("SINGLES")]) == 2 and self.wins_a == self.wins_b == 1:
            self.status = self.Status.IN_PROGRESS
        elif completed:
            self.status = self.Status.IN_PROGRESS
        if save:
            self.save(update_fields=["wins_a", "wins_b", "winner", "status"])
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
