from rest_framework import generics, permissions
from .models import Membership, Affiliation
from .serializers import MembershipSerializer, AffiliationSerializer
class MyMembershipsView(generics.ListCreateAPIView):
    serializer_class = MembershipSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Membership.objects.filter(user=self.request.user).select_related("organisation")
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
class MyAffiliationsView(generics.ListCreateAPIView):
    serializer_class = AffiliationSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Affiliation.objects.filter(user=self.request.user).select_related("organisation")
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
