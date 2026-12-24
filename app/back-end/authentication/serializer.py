import re

import requests
from django.core import signing
from rest_framework import serializers
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils.translation import gettext

from .confirmation import check_two_fa_code
from .models import User

TWO_FA_SALT = "authentication.two_fa"
TWO_FA_MAX_AGE = 5 * 60
OAUTH_TIMEOUT = 10


def make_two_fa_token(user):
    """Short-lived proof that the password step of a 2FA sign-in succeeded."""
    return signing.dumps({"id": user.id}, salt=TWO_FA_SALT)


def read_two_fa_token(token):
    try:
        return signing.loads(token, salt=TWO_FA_SALT, max_age=TWO_FA_MAX_AGE)["id"]
    except (signing.BadSignature, KeyError, TypeError):
        return None


def unique_name(name):
    """Turn a provider's login into a valid name that no other user has."""
    base = re.sub(r"[^a-zA-Z0-9_ ]", "_", name or "").strip()[:24] or "player"
    candidate, index = base, 1
    while (
        User.objects.filter(username=candidate).exists()
        or User.objects.filter(display_name=candidate).exists()
    ):
        index += 1
        candidate = f"{base}_{index}"
    return candidate


def get_or_create_social_user(email, name, **fields):
    user = User.objects.filter(email__iexact=email).first()
    if user is None:
        name = unique_name(name)
        user = User(
            email=email, username=name, display_name=name, is_local=False, **fields
        )
        user.set_unusable_password()
        user.save()
    return user


class UsersSignUpSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(max_length=55, min_length=8, allow_blank=False)
    password = serializers.CharField(
        write_only=True, max_length=100, min_length=8, required=True
    )

    class Meta:
        model = User
        fields = ("email", "password", "first_name", "last_name", "username", "display_name")

    def validate(self, data):
        password = data["password"]
        user = User(**{key: value for key, value in data.items() if key != "password"})
        try:
            validate_password(password, user)
        except ValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        return data

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User.objects.create(**validated_data)
        user.set_password(password)
        if not user.username:
            user.username = user.email.split("@")[0]
        user.save()
        return user


class UserSignInSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=55, min_length=8, allow_blank=False)
    password = serializers.CharField(
        write_only=True, max_length=100, min_length=8, required=True
    )

    def validate(self, data):
        user = authenticate(email=data.get("email"), password=data.get("password"))
        if not user:
            error = {"error": gettext("Wrong email or password.")}
            raise serializers.ValidationError(error)
        user.save(update_fields=["last_login"])
        data["user"] = user
        return data


class User2FASerializer(serializers.Serializer):
    otp = serializers.CharField(max_length=6)
    two_fa_token = serializers.CharField(required=False)

    def validate(self, data):
        """
        Two callers are allowed: a user finishing a sign-in, identified by the
        token the password step returned, and a signed-in user confirming the
        code while turning 2FA on.
        """
        request_user = self.context["request"].user
        if data.get("two_fa_token"):
            user_id = read_two_fa_token(data["two_fa_token"])
            user = User.objects.filter(id=user_id, is_2fa_enabled=True).first()
        elif request_user.is_authenticated:
            user = request_user
        else:
            user = None
        if user is None:
            raise serializers.ValidationError(
                {"error": gettext("Your sign-in has expired. Please sign in again.")}
            )
        if not check_two_fa_code(user, data["otp"]):
            raise serializers.ValidationError({"error": gettext("Invalid 2FA code.")})
        data["user"] = user
        return data


class SocialAuthSerializer(serializers.Serializer):
    def validate(self, data):
        """
        Validate method for SocialAuth serializer
        """
        token = self.context.get("access_token")
        platform = self.context.get("platform")
        headers = {"Authorization": f"Bearer {token}"}
        if platform == "github":
            try:
                url = "https://api.github.com/user"
                response = requests.get(url, headers=headers, timeout=OAUTH_TIMEOUT)
                response.raise_for_status()
                user_info = response.json()
                url1 = "https://api.github.com/user/emails"
                email_response = requests.get(url1, headers=headers, timeout=OAUTH_TIMEOUT)
                email_response.raise_for_status()
                email_info = email_response.json()
                # An unverified address could belong to someone else.
                verified = [item for item in email_info if item.get("verified")]
                verified.sort(key=lambda item: not item.get("primary"))
                email = verified[0]["email"] if verified else None
                if not email:
                    raise serializers.ValidationError(
                        gettext("No verified email on this GitHub account")
                    )
                first_name, _, last_name = (user_info.get("name") or "").partition(" ")
                get_or_create_social_user(
                    email,
                    user_info.get("login"),
                    first_name=first_name[:30],
                    last_name=last_name[:30],
                    image_url=user_info.get("avatar_url") or User.dft_img,
                )
                data["email"] = email
                return data
            except requests.exceptions.RequestException as e:
                error = gettext("Failed to fetch user data from %s") % "GitHub"
                raise serializers.ValidationError(error)
            except IntegrityError as e:
                raise serializers.ValidationError(gettext("Email already exists")) from e
        elif platform == "google":
            try:
                url = "https://www.googleapis.com/oauth2/v1/userinfo?alt=json"
                response = requests.get(url, headers=headers, timeout=OAUTH_TIMEOUT)
                response.raise_for_status()
                user_info = response.json()
                email = user_info["email"]
                get_or_create_social_user(
                    email,
                    user_info.get("name") or email.split("@")[0],
                    first_name=user_info.get("given_name", "")[:30],
                    last_name=user_info.get("family_name", "")[:30],
                    image_url=user_info.get("picture") or User.dft_img,
                )
                data["email"] = email
                return data
            except requests.exceptions.RequestException as e:
                error = gettext("Failed to fetch user data from %s") % "Google"
                raise serializers.ValidationError(error)
            except IntegrityError as e:
                raise serializers.ValidationError(gettext("Email already exists")) from e
        elif platform == "42":
            try:
                url = "https://api.intra.42.fr/v2/me"
                response = requests.get(url, headers=headers, timeout=OAUTH_TIMEOUT)
                response.raise_for_status()
                user_info = response.json()
                email = user_info["email"]
                campus = (user_info.get("campus") or [{}])[0]
                location = "/".join(
                    filter(None, [campus.get("country"), campus.get("city")])
                )
                get_or_create_social_user(
                    email,
                    user_info["login"],
                    first_name=(user_info.get("first_name") or "")[:30],
                    last_name=(user_info.get("last_name") or "")[:30],
                    image_url=(user_info.get("image") or {}).get("link")
                    or User.dft_img,
                    location=location or User.loc_text,
                )
                data["email"] = email
                return data
            except requests.exceptions.RequestException as e:
                raise serializers.ValidationError(gettext("Failed to fetch user data from %s") % "42")
            except IntegrityError as e:
                raise serializers.ValidationError(gettext("Email already exists")) from e
        else:
            return None
