"""Checks of 2FA codes and passwords, with a limit on wrong answers."""

from datetime import timedelta

import pyotp
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext, gettext_lazy
from rest_framework import serializers

from .models import User

MAX_FAILURES = 5
LOCK_TIME = timedelta(minutes=15)
LOCKED_MESSAGE = gettext_lazy("Too many wrong attempts. Try again in 15 minutes.")


def _check(user, is_correct):
    """Return whether the answer is right. After too many wrong ones, refuse all of them for a while."""
    # The row lock makes simultaneous guesses count one by one.
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        now = timezone.now()
        locked = user.locked_until is not None and user.locked_until > now
        correct = not locked and is_correct(user)
        if not locked:
            user.failed_checks = 0 if correct else user.failed_checks + 1
            user.locked_until = None
            if user.failed_checks >= MAX_FAILURES:
                user.failed_checks = 0
                user.locked_until = now + LOCK_TIME
            user.save(update_fields=["failed_checks", "locked_until"])
    # Raised after the transaction, which would otherwise forget the failure.
    if locked:
        raise serializers.ValidationError({"error": LOCKED_MESSAGE})
    return correct


def check_two_fa_code(user, code):
    return _check(
        user,
        lambda user: bool(user.two_fa_secret_key)
        and pyotp.TOTP(user.two_fa_secret_key).verify(code, valid_window=1),
    )


def check_password(user, password):
    return _check(user, lambda user: user.check_password(password))


def get_proof(user):
    """What confirm_identity() asks this user for: "code", "password" or None."""
    if user.is_2fa_enabled:
        return "code"
    # Older accounts made through a provider have an empty password, which Django calls usable.
    return "password" if user.password and user.has_usable_password() else None


def confirm_identity(user, password=None, code=None):
    """
    Ask for proof before a change that could take the account away from its owner: a 2FA code when
    2FA is on, otherwise the password. Accounts made through 42, Google or GitHub may have neither.
    """
    proof = get_proof(user)
    if proof == "code":
        if not code:
            raise serializers.ValidationError({"otp": gettext("Enter your 2FA code to confirm.")})
        if not check_two_fa_code(user, code):
            raise serializers.ValidationError({"error": gettext("Invalid 2FA code.")})
    elif proof == "password":
        if not password:
            raise serializers.ValidationError(
                {"current_password": gettext("Enter your current password to confirm.")}
            )
        if not check_password(user, password):
            raise serializers.ValidationError({"error": gettext("Wrong password.")})
