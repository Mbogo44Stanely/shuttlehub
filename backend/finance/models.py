import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class Wallet(models.Model):
    class OwnerType(models.TextChoices):
        PLAYER = "PLAYER", "Player"
        TEAM = "TEAM", "Team"
        ORGANISATION = "ORGANISATION", "Organisation"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_type = models.CharField(max_length=16, choices=OwnerType.choices)
    owner_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="hub_wallets")
    # Kept as a UUID reference to Phase One organisations to avoid hard-coupling
    # the finance app to organisation implementation details.
    owner_organisation_id = models.UUIDField(null=True, blank=True, db_index=True)
    currency = models.CharField(max_length=3, default="KES")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(owner_type="PLAYER", owner_user__isnull=False, owner_organisation_id__isnull=True) |
                           Q(owner_type__in=["TEAM", "ORGANISATION"], owner_user__isnull=True, owner_organisation_id__isnull=False)),
                name="wallet_owner_matches_owner_type"
            )
        ]

    def __str__(self):
        return f"{self.owner_type} wallet ({self.currency})"

class WalletTransaction(models.Model):
    class Type(models.TextChoices):
        CREDIT = "CREDIT", "Credit"
        DEBIT = "DEBIT", "Debit"
        REVERSAL = "REVERSAL", "Reversal"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        REVERSED = "REVERSED", "Reversed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(Wallet, on_delete=models.PROTECT, related_name="transactions")
    transaction_type = models.CharField(max_length=10, choices=Type.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="KES")
    reference = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=240, blank=True)
    external_reference = models.CharField(max_length=120, blank=True)
    initiated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="initiated_wallet_transactions")
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="wallet_transaction_amount_positive")]

class PaymentIntent(models.Model):
    """Payment gateway-neutral record. No live money movement is enabled in this phase."""
    class Provider(models.TextChoices):
        MPESA = "MPESA", "M-Pesa"
        BANK = "BANK", "Bank"
        CASH = "CASH", "Cash"
        INTERNAL = "INTERNAL", "Internal"

    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        PENDING = "PENDING", "Pending"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transaction = models.OneToOneField(WalletTransaction, on_delete=models.PROTECT, related_name="payment_intent")
    provider = models.CharField(max_length=12, choices=Provider.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CREATED)
    phone_number = models.CharField(max_length=20, blank=True)
    provider_checkout_id = models.CharField(max_length=120, blank=True)
    provider_receipt = models.CharField(max_length=120, blank=True)
    callback_payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
