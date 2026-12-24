from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.utils.translation import gettext
from rest_framework.serializers import ValidationError

from .confirmation import LOCKED_MESSAGE, check_two_fa_code


class TwoFactorAdminForm(AdminAuthenticationForm):
    """The admin site signs in on its own, so it asks for the 2FA code too."""

    otp = forms.CharField(
        label="2FA code",
        max_length=6,
        required=False,
        help_text="Only if two-factor authentication is on for your account.",
        widget=forms.TextInput(attrs={"form": "login-form", "autocomplete": "one-time-code"}),
    )

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_2fa_enabled:
            return
        code = self.cleaned_data.get("otp")
        if not code:
            raise forms.ValidationError(gettext("Enter your 2FA code."))
        try:
            correct = check_two_fa_code(user, code)
        except ValidationError as error:
            raise forms.ValidationError(LOCKED_MESSAGE) from error
        if not correct:
            raise forms.ValidationError(gettext("Invalid 2FA code."))
