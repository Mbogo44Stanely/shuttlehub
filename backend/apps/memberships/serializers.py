from rest_framework import serializers
from .models import Membership, Affiliation
class MembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = ("id", "membership_type", "organisation", "status", "membership_number", "joined_at", "expires_at")
        read_only_fields = ("id", "status", "membership_number", "joined_at")
class AffiliationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Affiliation
        fields = ("id", "organisation", "status", "is_primary", "started_at", "ended_at", "created_at")
        read_only_fields = ("id", "status", "started_at", "ended_at", "created_at")
