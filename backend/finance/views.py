from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from .models import Wallet, WalletTransaction
from .serializers import WalletSerializer, WalletTransactionSerializer

class MyWalletListView(generics.ListAPIView):
    serializer_class = WalletSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Wallet.objects.filter(owner_type="PLAYER", owner_user=self.request.user, is_active=True)

class WalletTransactionListView(generics.ListAPIView):
    serializer_class = WalletTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return WalletTransaction.objects.filter(wallet__owner_type="PLAYER", wallet__owner_user=self.request.user).select_related("wallet")
