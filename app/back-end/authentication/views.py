import urllib.parse
import requests
import pyotp

from django.conf import settings
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.utils.translation import gettext
from requests.exceptions import RequestException

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken, TokenError, AccessToken
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView

from drf_spectacular.utils import extend_schema_view, extend_schema

from ft_transcendence.utils import *
from .models import User
from .serializer import (
    UsersSignUpSerializer,
    UserSignInSerializer,
    User2FASerializer,
    SocialAuthSerializer,
    make_two_fa_token,
    OAUTH_TIMEOUT,
)


@extend_schema_view(post=extend_schema(summary="Verify Token", tags=["Authentication"]))
class VerifyTokenView(APIView):
    serializer_class = None

    def post(self, request, *args, **kwargs):
        try:
            token = request.data.get("token")
            access_token = AccessToken(token)
            user_id = access_token["user_id"]
            if User.objects.filter(id=user_id, is_active=True).exists():
                return Response({"detail": gettext("Token is valid")}, status=status.HTTP_200_OK)
            else:
                res_message = {"error": {gettext("User not found")}}
                return Response(res_message, status=status.HTTP_401_UNAUTHORIZED)
        except Exception as e:
            return Response({"detail": str(e)}, status=status.HTTP_401_UNAUTHORIZED)


class RefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except User.DoesNotExist:
            res_message = {"error": {gettext("User not found")}}
            return Response(res_message, status=status.HTTP_401_UNAUTHORIZED)


@extend_schema_view(
    post=extend_schema(
        summary="Sign Up",
        request=UsersSignUpSerializer,
        responses={
            200: signup_response_schema,
            400: error_response_schema,
            401: error_response_schema,
        },
        tags=["Authentication"],
    )
)
class SignUpView(APIView):
    serializer_class = UsersSignUpSerializer

    def post(self, request):
        email_ = request.data.get("email", None)
        username_ = request.data.get("username", None)
        display_name_ = request.data.get("display_name", None)
        if User.objects.filter(email=email_).exists():
            res_message = {"error": {gettext("Email already exists")}}
            return Response(res_message, status=status.HTTP_409_CONFLICT)
        if User.objects.filter(username=username_).exists():
            res_message = {"error": {gettext("Username already exists")}}
            return Response(res_message, status=status.HTTP_409_CONFLICT)
        if User.objects.filter(display_name=display_name_).exists():
            res_message = {"error": {gettext("display_name already exists")}}
            return Response(res_message, status=status.HTTP_409_CONFLICT)
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token = RefreshToken.for_user(user)
        data = serializer.data
        data["refresh"] = str(token)
        data["access"] = str(token.access_token)
        return Response(data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    post=extend_schema(
        summary="Sign In",
        description="Endpoint to sign in a user. Returns user information and authentication tokens.",
        request=UserSignInSerializer,
        responses={
            200: signin_response_schema,
            400: error_response_schema,
            401: error_response_schema,
        },
        tags=["Authentication"],
    )
)
class SignInView(APIView):
    serializer_class = UserSignInSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            data = serializer.validated_data
            response_data = {
                "email": str(data["user"]),
                "is_2fa_enabled": str(data["user"].is_2fa_enabled),
            }
            if not data["user"].is_2fa_enabled:
                refresh = RefreshToken.for_user(data["user"])
                response_data["refresh"] = str(refresh)
                response_data["access"] = str(refresh.access_token)
            else:
                response_data["two_fa_token"] = make_two_fa_token(data["user"])
            return Response(response_data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_401_UNAUTHORIZED)


@extend_schema_view(post=extend_schema(summary="Sign In 2FA", tags=["Authentication"]))
class SignIn2Fa(APIView):
    serializer_class = User2FASerializer

    def post(self, request):
        """
        Post function
        """
        serializer = self.serializer_class(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            user = serializer.validated_data["user"]
            refresh = RefreshToken.for_user(user)
            res_message = {
                "refresh": str(refresh),
                "access": str(refresh.access_token),
            }
            return Response(res_message, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_401_UNAUTHORIZED)


@extend_schema_view(post=extend_schema(summary="Enable 2Fa", tags=["Settings"]))
class Control2Fa(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        try:
            user_obj = User.objects.get(id=user.id)
            if user_obj.is_2fa_enabled:
                # A new secret here would lock the user out of their account.
                return Response(
                    {"error": {gettext("2FA is already enabled")}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user_obj.two_fa_secret_key = pyotp.random_base32()
            user_obj.save(update_fields=["two_fa_secret_key"])
            url_code = pyotp.totp.TOTP(user_obj.two_fa_secret_key).provisioning_uri(
                name=user_obj.email, issuer_name="ft_transcendence"
            )
            res_message = {"url": url_code, "email": user_obj.email}
            return Response(res_message, status=status.HTTP_200_OK)
        except User.DoesNotExist:
            return Response(
                {"error": {gettext("User does not exist")}}, status=status.HTTP_400_BAD_REQUEST
            )


@extend_schema_view(post=extend_schema(summary="Sign Out", tags=["Authentication"]))
class SignOutView(APIView):
    def post(self, request):
        """Post function for logging out"""
        refresh_token = request.data.get("refresh")

        if refresh_token is None:
            res_message = {"error": {gettext("Refresh token is required")}}
            return Response(res_message, status=status.HTTP_400_BAD_REQUEST)

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            res_message = {"success": {gettext("Successfully logged out")}}
            return Response(res_message, status=status.HTTP_200_OK)
        except TokenError as e:
            res_message = {"error": {gettext("Invalid or expired refresh token")}}
            return Response(res_message, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            res_message = {"error": {gettext("An unexpected error occurred")}}
            return Response(res_message, status=status.HTTP_400_BAD_REQUEST)


def has_keys(platform):
    """Whether the server has what it takes to sign players in through this provider."""
    name = {"42": "FORTYTWO"}.get(platform, platform.upper())
    return all(getattr(settings, f"{name}_{key}") for key in ("CLIENT_ID", "CLIENT_SECRET", "REDIRECT_URI"))


@extend_schema_view(
    get=extend_schema(summary="Social Auth Providers", tags=["Authentication"])
)
class SocialAuthProvidersView(APIView):
    serializer_class = None
    # Whoever is signing in may still have an old token, which is no reason to refuse
    authentication_classes = []

    def get(self, request):
        """Which providers can be used. The buttons of the others are disabled."""
        return Response({platform: has_keys(platform) for platform in ("google", "github", "42")})


class SocialAuthView(APIView):
    """The browser opens these addresses itself, so an error leads to a page instead of JSON."""

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        if response.status_code >= 400:
            return self.error_page(401)
        return response

    def error_page(self, code):
        """One of the front end's /error pages."""
        return HttpResponseRedirect(f"{settings.FRONTEND_HOST}/error/{code}")


@extend_schema_view(
    get=extend_schema(summary="Social Auth Exchange", tags=["Authentication"])
)
class SocialAuthExchangeView(SocialAuthView):
    serializer_class = SocialAuthSerializer

    def get(self, request, platform):
        code = request.GET.get("code")
        platform = platform.lower()
        if not code:
            res_message = {"error": {gettext("No code provided")}}
            return Response(res_message, status=status.HTTP_400_BAD_REQUEST)
        if platform == "github":
            data = {
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.GITHUB_REDIRECT_URI,
            }
            url = "https://github.com/login/oauth/access_token"
        elif platform == "google":
            data = {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "response_type": "code",
                "grant_type": "authorization_code",
            }
            url = "https://oauth2.googleapis.com/token"
        elif platform == "42":
            data = {
                "grant_type": "authorization_code",
                "client_id": settings.FORTYTWO_CLIENT_ID,
                "client_secret": settings.FORTYTWO_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.FORTYTWO_REDIRECT_URI,
            }
            url = "https://api.intra.42.fr/oauth/token"
        headers = {"Accept": "application/json"}
        try:
            response = requests.post(url, data=data, headers=headers, timeout=OAUTH_TIMEOUT)
            response.raise_for_status()
        except RequestException:
            return self.error_page(502)
        access_token = response.json().get("access_token")
        context_ = {"platform": platform, "access_token": access_token}
        serializer = self.serializer_class(data=request.data, context=context_)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data.get("email")
        try:
            user = User.objects.get(email=email)
        except User.objects.model.DoesNotExist:
            res_message = {"error": {gettext("User does not exist")}}
            return Response(res_message, status=status.HTTP_400_BAD_REQUEST)
        if user.is_active and user.is_2fa_enabled:
            # The provider replaces the password, not the second factor.
            query = urllib.parse.urlencode({"two_fa_token": make_two_fa_token(user)})
            return HttpResponseRedirect(f"{settings.FRONTEND_HOST}/sign-in?{query}")
        if user.is_active:
            refresh = RefreshToken.for_user(user)
            access_token = refresh.access_token
            response = HttpResponseRedirect(settings.FRONTEND_HOST + "/game")
            response.set_cookie("access", access_token)
            response.set_cookie("refresh", refresh)
            return response
        else:
            res_message = {"error": gettext("Invalid credentials")}
            return Response(res_message, status=status.HTTP_400_BAD_REQUEST)


@extend_schema_view(
    get=extend_schema(summary="Social Auth Redirect", tags=["Authentication"])
)
class SocialAuthRedirectView(SocialAuthView):
    serializer_class = None

    def get(self, request, platform):
        platform = platform.lower()
        if not has_keys(platform):
            return self.error_page(503)
        if platform == "github":
            CLIENT_ID = settings.GITHUB_CLIENT_ID
            REDIRECT_URI = settings.GITHUB_REDIRECT_URI
            url = (
                f"https://github.com/login/oauth/authorize?client_id={CLIENT_ID}"
                f"&redirect_uri={REDIRECT_URI}&scope=user:email"
            )
            return redirect(url)
        elif platform == "google":
            CLIENT_ID = settings.GOOGLE_CLIENT_ID
            REDIRECT_URI = settings.GOOGLE_REDIRECT_URI
            SCOPE = (
                "https://www.googleapis.com/auth/userinfo.profile"
                " https://www.googleapis.com/auth/userinfo.email"
            )
            url = (
                f"https://accounts.google.com/o/oauth2/v2/auth?client_id={CLIENT_ID}"
                f"&redirect_uri={REDIRECT_URI}&scope={urllib.parse.quote(SCOPE)}&response_type=code"
            )
            return redirect(url)
        elif platform == "42":
            CLIENT_ID = settings.FORTYTWO_CLIENT_ID
            REDIRECT_URI = settings.FORTYTWO_REDIRECT_URI
            SCOPE = "public"
            url = (
                f"https://api.intra.42.fr/oauth/authorize?client_id={CLIENT_ID}"
                f"&redirect_uri={REDIRECT_URI}&scope={SCOPE}&response_type=code"
            )
            return redirect(url)
        return None
