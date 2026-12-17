from rest_framework import serializers
from .models import Wallet, WalletTransaction, PaymentIntent

class WalletSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wallet
        fields = ["id", "owner_type", "owner_user", "owner_organisation_id", "currency", "is_active", "created_at"]
        read_only_fields = ["id", "owner_user", "owner_organisation_id", "created_at"]

class WalletTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTransaction
        fields = ["id", "wallet", "transaction_type", "status", "amount", "currency", "reference", "description", "external_reference", "created_at", "completed_at"]
        read_only_fields = ["id", "status", "external_reference", "created_at", "completed_at"]
