import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone

class PlayerProfile(models.Model):
    """Sports identity attached one-to-one to the Phase One account."""
    class Gender(models.TextChoices):
        MALE = "MALE", "Male"
        FEMALE = "FEMALE", "Female"
        OTHER = "OTHER", "Other"
        PREFER_NOT = "PREFER_NOT", "Prefer not to say"

    class PlayingLevel(models.TextChoices):
        BEGINNER = "BEGINNER", "Beginner"
        INTERMEDIATE = "INTERMEDIATE", "Intermediate"
        ADVANCED = "ADVANCED", "Advanced"
        ELITE = "ELITE", "Elite"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="player_profile")
    display_name = models.CharField(max_length=120, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=16, choices=Gender.choices, blank=True)
    county = models.CharField(max_length=80, blank=True)
    town = models.CharField(max_length=80, blank=True)
    playing_level = models.CharField(max_length=16, choices=PlayingLevel.choices, default=PlayingLevel.BEGINNER)
    dominant_hand = models.CharField(max_length=10, choices=[("RIGHT","Right"),("LEFT","Left")], blank=True)
    bio = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=30, blank=True)
    is_available_for_selection = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name or str(self.user)

class Season(models.Model):
    name = models.CharField(max_length=100, unique=True)
    starts_on = models.DateField()
    ends_on = models.DateField()
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_on"]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.ends_on < self.starts_on:
            raise ValidationError("Season end date cannot be before its start date.")

    def __str__(self):
        return self.name

class Competition(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        REGISTRATION = "REGISTRATION", "Registration open"
        ONGOING = "ONGOING", "Ongoing"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    name = models.CharField(max_length=160)
    season = models.ForeignKey(Season, on_delete=models.PROTECT, related_name="competitions")
    description = models.TextField(blank=True)
    venue = models.CharField(max_length=180, blank=True)
    county = models.CharField(max_length=80, blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    registration_deadline = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    entry_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_competitions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]

    def __str__(self):
        return self.name

class CompetitionEntry(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name="entries")
    player = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="competition_entries")
    entry_status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    category = models.CharField(max_length=60, blank=True, help_text="e.g. Men's Singles, Women's Doubles")
    partner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="doubles_entries")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["competition", "player", "category"], name="uniq_competition_player_category")]

    def __str__(self):
        return f"{self.player} - {self.competition}"

class Match(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        LIVE = "LIVE", "Live"
        COMPLETED = "COMPLETED", "Completed"
        WALKOVER = "WALKOVER", "Walkover"
        CANCELLED = "CANCELLED", "Cancelled"

    competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name="matches")
    round_name = models.CharField(max_length=80, blank=True)
    match_number = models.PositiveIntegerField(default=1)
    category = models.CharField(max_length=60, blank=True)
    player_a = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="matches_as_a")
    player_b = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="matches_as_b")
    scheduled_at = models.DateTimeField(null=True, blank=True)
    court = models.CharField(max_length=40, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SCHEDULED)
    winner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="matches_won")
    score_summary = models.CharField(max_length=160, blank=True, help_text="Example: 21-17, 18-21, 21-15")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="recorded_matches")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_at", "match_number"]
        constraints = [models.CheckConstraint(condition=~models.Q(player_a=models.F("player_b")), name="match_players_must_differ")]

    def __str__(self):
        return f"{self.competition}: {self.player_a} vs {self.player_b}"

class TrainingSession(models.Model):
    class SessionType(models.TextChoices):
        FITNESS = "FITNESS", "Fitness"
        TECHNICAL = "TECHNICAL", "Technical"
        TACTICAL = "TACTICAL", "Tactical"
        MATCH_PLAY = "MATCH_PLAY", "Match play"
        OTHER = "OTHER", "Other"

    title = models.CharField(max_length=140)
    description = models.TextField(blank=True)
    session_type = models.CharField(max_length=12, choices=SessionType.choices, default=SessionType.TECHNICAL)
    venue = models.CharField(max_length=180, blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    coach = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="coached_sessions")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_training_sessions")
    capacity = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]

    def __str__(self):
        return self.title

class TrainingAttendance(models.Model):
    class Status(models.TextChoices):
        REGISTERED = "REGISTERED", "Registered"
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        EXCUSED = "EXCUSED", "Excused"

    session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name="attendance")
    player = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="training_attendance")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REGISTERED)
    notes = models.CharField(max_length=240, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="attendance_marked")
    marked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["session", "player"], name="uniq_training_session_player")]

    def __str__(self):
        return f"{self.player} - {self.session} ({self.status})"
