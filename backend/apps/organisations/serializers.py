from rest_framework import serializers
from .models import Organisation
class OrganisationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organisation
        fields = ("id", "name", "slug", "organisation_type", "parent", "description", "country", "county", "town", "email", "phone_number", "status", "created_at")
        read_only_fields = ("id", "status", "created_at")
