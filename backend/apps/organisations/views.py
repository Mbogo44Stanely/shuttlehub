from rest_framework import generics, permissions
from .models import Organisation
from .serializers import OrganisationSerializer
class OrganisationListCreateView(generics.ListCreateAPIView):
    serializer_class = OrganisationSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        qs = Organisation.objects.select_related("parent").all()
        kind = self.request.query_params.get("type")
        return qs.filter(organisation_type=kind.upper()) if kind else qs
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
