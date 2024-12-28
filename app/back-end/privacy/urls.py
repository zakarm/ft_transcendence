from django.urls import path

from .views import AccountPrivacyView, AnonymizeView, DeleteAccountView, ExportView

urlpatterns = [
    path("account/privacy", AccountPrivacyView.as_view(), name="account-privacy"),
    path("account/export", ExportView.as_view(), name="account-export"),
    path("account/anonymize", AnonymizeView.as_view(), name="account-anonymize"),
    path("account/delete", DeleteAccountView.as_view(), name="account-delete"),
]
