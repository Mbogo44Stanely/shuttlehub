import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class CompetitionManager(models.Model):
    """Users authorised to operate a particular competition."""
    competition = models.ForeignKey("sport.Competition", on_delete=models.CASCADE, related_name="engine_managers")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="managed_competitions")
    can_manage_draws = models.BooleanField(default=True)
    can_record_results = models.BooleanField(default=True)
    can_schedule = models.BooleanField(default=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["competition", "user"], name="uniq_competition_engine_manager")]

    def __str__(self):
        return f"{self.user} manages {self.competition}"

class CompetitionDivision(models.Model):
    class Format(models.TextChoices):
        KNOCKOUT = "KNOCKOUT", "Single elimination"
        ROUND_ROBIN = "ROUND_ROBIN", "Round robin"

    class Status(models.TextChoices):
        SETUP = "SETUP", "Setup"
        DRAWN = "DRAWN", "Draw generated"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "COMPLETED", "Completed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    competition = models.ForeignKey("sport.Competition", on_delete=models.CASCADE, related_name="engine_divisions")
    name = models.CharField(max_length=100, help_text="Example: Men's Singles, Mixed Doubles")
    category_key = models.CharField(max_length=60, help_text="Must match the category used on approved competition entries")
    format = models.CharField(max_length=16, choices=Format.choices, default=Format.KNOCKOUT)
    best_of = models.PositiveSmallIntegerField(default=3)
    points_to_win = models.PositiveSmallIntegerField(default=21)
    win_by = models.PositiveSmallIntegerField(default=2)
    cap_points = models.PositiveSmallIntegerField(default=30)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SETUP)
    draw_locked = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_competition_divisions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["competition", "name"]
        constraints = [models.UniqueConstraint(fields=["competition", "category_key"], name="uniq_competition_division_category")]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.best_of < 1 or self.best_of % 2 == 0:
            raise ValidationError({"best_of": "Best-of must be an odd positive number."})
        if self.points_to_win < 1 or self.cap_points < self.points_to_win:
            raise ValidationError("Invalid badminton scoring configuration.")
        if self.win_by < 1:
            raise ValidationError({"win_by": "Win-by must be at least one point."})

    def __str__(self):
        return f"{self.competition}: {self.name}"

class DrawParticipant(models.Model):
    division = models.ForeignKey(CompetitionDivision, on_delete=models.CASCADE, related_name="participants")
    entry = models.ForeignKey("sport.CompetitionEntry", on_delete=models.PROTECT, related_name="draw_slots")
    seed = models.PositiveSmallIntegerField(null=True, blank=True)
    draw_position = models.PositiveSmallIntegerField()
    is_eliminated = models.BooleanField(default=False)
    final_position = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["draw_position"]
        constraints = [
            models.UniqueConstraint(fields=["division", "entry"], name="uniq_entry_per_division"),
            models.UniqueConstraint(fields=["division", "draw_position"], name="uniq_division_draw_position"),
        ]

    @property
    def display_name(self):
        entry = self.entry
        first = str(entry.player)
        if entry.partner_id:
            return f"{first} / {entry.partner}"
        return first

    def __str__(self):
        return self.display_name

class CompetitionRound(models.Model):
    division = models.ForeignKey(CompetitionDivision, on_delete=models.CASCADE, related_name="rounds")
    number = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=80)
    is_complete = models.BooleanField(default=False)

    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["division", "number"], name="uniq_division_round")]

    def __str__(self):
        return f"{self.division.name}: {self.name}"

class EngineMatch(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting for participants"
        SCHEDULED = "SCHEDULED", "Scheduled"
        LIVE = "LIVE", "Live"
        COMPLETED = "COMPLETED", "Completed"
        WALKOVER = "WALKOVER", "Walkover"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    division = models.ForeignKey(CompetitionDivision, on_delete=models.CASCADE, related_name="matches")
    round = models.ForeignKey(CompetitionRound, on_delete=models.CASCADE, related_name="matches")
    match_number = models.PositiveSmallIntegerField()
    slot_number = models.PositiveSmallIntegerField(default=1)
    participant_a = models.ForeignKey(DrawParticipant, on_delete=models.PROTECT, null=True, blank=True, related_name="matches_as_a")
    participant_b = models.ForeignKey(DrawParticipant, on_delete=models.PROTECT, null=True, blank=True, related_name="matches_as_b")
    winner = models.ForeignKey(DrawParticipant, on_delete=models.PROTECT, null=True, blank=True, related_name="matches_won")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.WAITING)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    court_name = models.CharField(max_length=60, blank=True)
    umpire_name = models.CharField(max_length=120, blank=True)
    result_recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="engine_results_recorded")
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["round__number", "match_number"]
        constraints = [
            models.UniqueConstraint(fields=["division", "round", "match_number"], name="uniq_division_round_match"),
            models.CheckConstraint(condition=Q(participant_a__isnull=True) | Q(participant_b__isnull=True) | ~Q(participant_a=models.F("participant_b")), name="engine_match_participants_differ"),
        ]

    @property
    def label(self):
        return f"{self.round.name} - Match {self.match_number}"

    def __str__(self):
        return f"{self.division.name} / {self.label}"

class GameScore(models.Model):
    match = models.ForeignKey(EngineMatch, on_delete=models.CASCADE, related_name="games")
    game_number = models.PositiveSmallIntegerField()
    score_a = models.PositiveSmallIntegerField()
    score_b = models.PositiveSmallIntegerField()
    winner_side = models.CharField(max_length=1, choices=[("A", "A"), ("B", "B")])

    class Meta:
        ordering = ["game_number"]
        constraints = [models.UniqueConstraint(fields=["match", "game_number"], name="uniq_match_game_number")]

class CompetitionCourt(models.Model):
    competition = models.ForeignKey("sport.Competition", on_delete=models.CASCADE, related_name="engine_courts")
    name = models.CharField(max_length=60)
    venue = models.CharField(max_length=160, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["competition", "name"], name="uniq_competition_court")]

    def __str__(self):
        return f"{self.name} ({self.competition})"

class CompetitionEvent(models.Model):
    competition = models.ForeignKey("sport.Competition", on_delete=models.CASCADE, related_name="engine_events")
    division = models.ForeignKey(CompetitionDivision, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    event_type = models.CharField(max_length=50)
    description = models.CharField(max_length=240)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


# PHASE 6B: PERSISTENT LIVE SCORING
from django.conf import settings as live_settings
from django.db import models as live_models


class LiveMatchState(live_models.Model):
    class Status(live_models.TextChoices):
        READY = "READY", "Ready"
        LIVE = "LIVE", "Live"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"

    match = live_models.OneToOneField(
        "competition_engine.EngineMatch",
        on_delete=live_models.CASCADE,
        related_name="live_state",
    )
    status = live_models.CharField(
        max_length=12, choices=Status.choices, default=Status.READY
    )
    current_game = live_models.PositiveSmallIntegerField(default=1)
    score_a = live_models.PositiveSmallIntegerField(default=0)
    score_b = live_models.PositiveSmallIntegerField(default=0)
    games_a = live_models.PositiveSmallIntegerField(default=0)
    games_b = live_models.PositiveSmallIntegerField(default=0)
    server_side = live_models.CharField(
        max_length=1, choices=[("A", "A"), ("B", "B")], default="A"
    )
    completed_games = live_models.JSONField(default=list, blank=True)
    version = live_models.PositiveIntegerField(default=0)
    started_at = live_models.DateTimeField(null=True, blank=True)
    updated_at = live_models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Live score: {self.match}"


class LiveScoreEvent(live_models.Model):
    class EventType(live_models.TextChoices):
        POINT_A = "POINT_A", "Point to A"
        POINT_B = "POINT_B", "Point to B"
        STARTED = "STARTED", "Started"
        PAUSED = "PAUSED", "Paused"
        RESUMED = "RESUMED", "Resumed"

    state = live_models.ForeignKey(
        LiveMatchState, on_delete=live_models.CASCADE, related_name="events"
    )
    sequence = live_models.PositiveIntegerField()
    event_type = live_models.CharField(max_length=12, choices=EventType.choices)
    game_number = live_models.PositiveSmallIntegerField()
    score_a = live_models.PositiveSmallIntegerField()
    score_b = live_models.PositiveSmallIntegerField()
    games_a = live_models.PositiveSmallIntegerField()
    games_b = live_models.PositiveSmallIntegerField()
    server_side = live_models.CharField(max_length=1)
    actor = live_models.ForeignKey(
        live_settings.AUTH_USER_MODEL,
        on_delete=live_models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = live_models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [
            live_models.UniqueConstraint(
                fields=["state", "sequence"],
                name="uniq_live_score_event_sequence",
            )
        ]
