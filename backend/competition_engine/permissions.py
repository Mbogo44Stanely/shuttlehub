from rest_framework.permissions import BasePermission, SAFE_METHODS
from .models import CompetitionManager

class CompetitionAccess(BasePermission):
    """Read access for authenticated users; write access for staff or assigned managers."""
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        competition = getattr(obj, "competition", None)
        if competition is None and hasattr(obj, "division"):
            competition = obj.division.competition
        if request.method in SAFE_METHODS:
            return True
        if request.user.is_staff or request.user.is_superuser:
            return True
        if competition is None:
            return False
        return CompetitionManager.objects.filter(competition=competition, user=request.user).exists()
