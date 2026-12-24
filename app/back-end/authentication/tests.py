from unittest import mock

import pyotp
from django.test import Client, RequestFactory, SimpleTestCase, override_settings
from django.utils import timezone
from requests.exceptions import RequestException
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from ft_transcendence.urls import server_error
from .confirmation import LOCKED_MESSAGE, MAX_FAILURES
from .models import User
from .serializer import make_two_fa_token

PASSWORD = "a-Long-passw0rd"


def create_user(username, **fields):
    return User.objects.create_user(
        email=f"{username}@example.com",
        password=PASSWORD,
        username=username,
        display_name=username,
        **fields,
    )


class SignUpTest(APITestCase):
    def sign_up(self, **changes):
        data = {
            "email": "player@example.com",
            "username": "player",
            "display_name": "player",
            "first_name": "Some",
            "last_name": "Player",
            "password": PASSWORD,
            **changes,
        }
        return self.client.post("/api/sign-up", data, format="json")

    def test_sign_up_creates_a_user_and_signs_them_in(self):
        response = self.sign_up()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", response.data)
        self.assertNotIn("password", response.data)
        self.assertTrue(User.objects.get(username="player").check_password(PASSWORD))

    def test_duplicates_are_refused(self):
        self.sign_up()
        for changes in (
            {},
            {"email": "other@example.com"},
            {"email": "other@example.com", "username": "other"},
        ):
            self.assertEqual(
                self.sign_up(**changes).status_code, status.HTTP_409_CONFLICT
            )

    def test_short_password_is_refused(self):
        response = self.sign_up(password="admin")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_weak_passwords_are_refused(self):
        for password in ("12345678", "password123", "player@example.com"):
            with self.subTest(password=password):
                response = self.sign_up(password=password)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("password", response.data)
        self.assertEqual(User.objects.count(), 0)


class SignInTest(APITestCase):
    def setUp(self):
        self.user = create_user("player")

    def sign_in(self, password=PASSWORD):
        return self.client.post(
            "/api/sign-in",
            {"email": self.user.email, "password": password},
            format="json",
        )

    def test_sign_in(self):
        response = self.sign_in()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["is_2fa_enabled"], "False")
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_wrong_password(self):
        response = self.sign_in("not the password")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_no_other_route_gives_tokens_for_a_password(self):
        response = self.client.post(
            "/api/token", {"email": self.user.email, "password": PASSWORD}
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_verify_and_sign_out(self):
        tokens = self.sign_in().data
        response = self.client.post("/api/verify", {"token": tokens["access"]})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.post("/api/verify", {"token": "nonsense"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        data = {"refresh": tokens["refresh"]}
        response = self.client.post("/api/sign-out", data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.post("/api/refresh", data)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class TwoFactorTest(APITestCase):
    def setUp(self):
        self.user = create_user("player")
        self.secret = pyotp.random_base32()

    def enable(self):
        self.user.two_fa_secret_key = self.secret
        self.user.is_2fa_enabled = True
        self.user.save()

    def send_code(self, code=None, **data):
        data["otp"] = code or pyotp.TOTP(self.secret).now()
        return self.client.post("/api/two-fa", data, format="json")

    def wrong_code(self):
        code = pyotp.TOTP(self.secret).now()
        return code[:-1] + str((int(code[-1]) + 5) % 10)

    def test_password_step_does_not_leak_the_secret(self):
        self.enable()
        response = self.client.post(
            "/api/sign-in", {"email": self.user.email, "password": PASSWORD}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("access", response.data)
        self.assertNotIn(self.secret, str(response.data))
        response = self.send_code(two_fa_token=response.data["two_fa_token"])
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        token = AccessToken(response.data["access"])
        self.assertEqual(str(token["user_id"]), str(self.user.id))

    def test_a_code_alone_is_not_enough(self):
        self.enable()
        for data in ({}, {"two_fa_token": "forged"}, {"email": self.user.email}):
            self.assertEqual(
                self.send_code(**data).status_code, status.HTTP_401_UNAUTHORIZED
            )

    def test_wrong_code(self):
        self.enable()
        response = self.send_code(
            self.wrong_code(), two_fa_token=make_two_fa_token(self.user)
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_wrong_codes_lock_the_check_for_a_while(self):
        self.enable()
        token = make_two_fa_token(self.user)
        for _ in range(MAX_FAILURES):
            self.send_code(self.wrong_code(), two_fa_token=token)
        # Signing in with the password again must not bring new guesses.
        response = self.send_code(two_fa_token=make_two_fa_token(self.user))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"], [LOCKED_MESSAGE])
        User.objects.update(locked_until=timezone.now())
        response = self.send_code(two_fa_token=token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_a_right_code_forgets_the_wrong_ones(self):
        self.enable()
        token = make_two_fa_token(self.user)
        for _ in range(2):
            for _ in range(MAX_FAILURES - 1):
                self.send_code(self.wrong_code(), two_fa_token=token)
            response = self.send_code(two_fa_token=token)
            self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_the_admin_site_asks_for_the_code(self):
        self.enable()
        User.objects.update(is_staff=True, is_superuser=True)
        self.assertContains(self.client.get("/admin/login/"), 'name="otp"')
        data = {"username": self.user.email, "password": PASSWORD}
        for code in ("", self.wrong_code()):
            self.client.post("/admin/login/", {**data, "otp": code})
            self.assertNotIn("_auth_user_id", self.client.session)
        data["otp"] = pyotp.TOTP(self.secret).now()
        self.client.post("/admin/login/", data)
        self.assertIn("_auth_user_id", self.client.session)

    def test_set_up(self):
        self.client.force_authenticate(self.user)
        response = self.client.post("/api/control-2fa")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.secret = self.user.two_fa_secret_key
        self.assertIn(self.secret, response.data["url"])
        self.assertEqual(self.send_code().status_code, status.HTTP_200_OK)
        self.enable()
        # A second set-up would replace the secret and lock the user out.
        response = self.client.post("/api/control-2fa")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class SocialSignInTest(APITestCase):
    def callback(self, emails, login="octo-cat"):
        profile = {"login": login, "name": "Octo Cat", "avatar_url": None}

        def get(url, **kwargs):
            reply = mock.Mock()
            reply.json.return_value = emails if url.endswith("emails") else profile
            return reply

        with mock.patch("requests.get", side_effect=get), mock.patch("requests.post"):
            return self.client.get("/api/social/github/callback?code=abc")

    def test_new_user_gets_a_free_name(self):
        create_user("octo_cat")
        response = self.callback(
            [{"email": "octo@example.com", "verified": True, "primary": True}]
        )
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertIn("access", response.cookies)
        user = User.objects.get(email="octo@example.com")
        self.assertEqual(user.username, "octo_cat_2")
        self.assertFalse(user.is_local)

    def test_unverified_email_is_refused(self):
        create_user("victim")
        response = self.callback([{"email": "victim@example.com", "verified": False}])
        self.assertTrue(response.url.endswith("/error/401"))
        self.assertNotIn("access", response.cookies)

    def test_refusing_at_the_provider_leads_to_a_page(self):
        response = self.client.get("/api/social/42/callback?error=access_denied")
        self.assertTrue(response.url.endswith("/error/401"))

    def test_a_provider_that_fails_leads_to_a_page(self):
        with mock.patch("requests.post", side_effect=RequestException):
            response = self.client.get("/api/social/github/callback?code=abc")
        self.assertTrue(response.url.endswith("/error/502"))

    def test_a_provider_without_keys_leads_to_a_page(self):
        with override_settings(GITHUB_CLIENT_ID="id", GITHUB_CLIENT_SECRET=None):
            response = self.client.get("/api/social/github/redirect")
        self.assertTrue(response.url.endswith("/error/503"))
        with override_settings(
            GITHUB_CLIENT_ID="id", GITHUB_CLIENT_SECRET="secret", GITHUB_REDIRECT_URI="https://localhost"
        ):
            response = self.client.get("/api/social/github/redirect")
        self.assertTrue(response.url.startswith("https://github.com/login/oauth/"))

    @override_settings(
        GITHUB_CLIENT_ID="id",
        GITHUB_CLIENT_SECRET="secret",
        GITHUB_REDIRECT_URI="https://localhost",
        GOOGLE_CLIENT_ID="id",
        GOOGLE_CLIENT_SECRET="",
        GOOGLE_REDIRECT_URI="https://localhost",
        FORTYTWO_CLIENT_ID=None,
        FORTYTWO_CLIENT_SECRET=None,
        FORTYTWO_REDIRECT_URI=None,
    )
    def test_only_providers_with_all_their_keys_can_be_used(self):
        response = self.client.get("/api/social", HTTP_AUTHORIZATION="Bearer old")
        self.assertEqual(response.data, {"google": False, "github": True, "42": False})

    def test_second_factor_is_still_required(self):
        create_user(
            "player", is_2fa_enabled=True, two_fa_secret_key=pyotp.random_base32()
        )
        response = self.callback([{"email": "player@example.com", "verified": True}])
        self.assertIn("/sign-in?two_fa_token=", response.url)
        self.assertNotIn("access", response.cookies)


class ErrorPagesTest(SimpleTestCase):
    def test_the_admin_site_gets_a_page_and_the_api_gets_json(self):
        page = server_error(RequestFactory().get("/admin/"))
        self.assertContains(page, "This page stopped working", status_code=500)
        answer = server_error(RequestFactory().get("/api/dashboard"))
        self.assertEqual(answer.status_code, 500)
        self.assertIn(b"Something went wrong on the server", answer.content)

    def test_a_form_without_its_token_gets_a_page(self):
        page = Client(enforce_csrf_checks=True).post("/admin/login/", {})
        self.assertContains(page, "Form expired", status_code=403)
