from django.urls import path
from .views import MyWalletListView, WalletTransactionListView

urlpatterns = [
    path("wallets/me/", MyWalletListView.as_view(), name="my-wallets"),
    path("wallets/me/transactions/", WalletTransactionListView.as_view(), name="my-wallet-transactions"),
]
