from rest_framework import serializers
from .models import User, Role, UserRole
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "phone_number", "profile_photo", "is_profile_complete", "date_joined", "is_staff", "is_superuser")
        read_only_fields = ("id", "is_profile_complete", "date_joined", "is_staff", "is_superuser")
class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=10)
    password_confirm = serializers.CharField(write_only=True)
    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "phone_number", "password", "password_confirm")
    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        attrs.pop("password_confirm")
        return attrs
    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)
class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ("id", "code", "name", "description")
class UserRoleSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)
    class Meta:
        model = UserRole
        fields = ("id", "role", "organisation", "assigned_at")
