import uuid
from django.conf import settings
from django.db import models

class Organisation(models.Model):
    class Type(models.TextChoices):
        PLATFORM = "PLATFORM", "Platform"
        REGION = "REGION", "Regional community"
        UNIVERSITY = "UNIVERSITY", "University"
        CLUB = "CLUB", "Club"
        TEAM = "TEAM", "Team"
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        ARCHIVED = "ARCHIVED", "Archived"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    organisation_type = models.CharField(max_length=20, choices=Type.choices)
    parent = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="children")
    description = models.TextField(blank=True)
    country = models.CharField(max_length=2, default="KE")
    county = models.CharField(max_length=100, blank=True)
    town = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="organisations_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["organisation_type", "status"]), models.Index(fields=["parent", "organisation_type"])]
    def __str__(self): return f"{self.name} ({self.get_organisation_type_display()})"

class OrganisationProfile(models.Model):
    organisation = models.OneToOneField(Organisation, on_delete=models.CASCADE, related_name="profile")
    institution_code = models.CharField(max_length=80, blank=True)
    website = models.URLField(blank=True)
    logo_url = models.URLField(blank=True)
    established_year = models.PositiveSmallIntegerField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="organisations_verified")
    def __str__(self): return f"Profile: {self.organisation.name}"
