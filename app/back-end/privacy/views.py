"""What players can do with their own data: download it, anonymize it, or delete the account."""

from django.utils.translation import gettext
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from authentication.confirmation import confirm_identity, get_proof

from .erase import StillPlaying, anonymize, delete_account, leave_games
from .export import export_data


class ProofSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=100, required=False)
    otp = serializers.CharField(max_length=6, required=False, help_text="When 2FA is on")


class DeletionSerializer(ProofSerializer):
    username = serializers.CharField(help_text="Your username, to show that you mean it")

    def validate_username(self, value):
        if value != self.context["request"].user.username:
            raise serializers.ValidationError(gettext("This is not your username."))
        return value


REMOVED = {
    200: OpenApiResponse(
        OpenApiTypes.OBJECT, description="Done, with the addresses of the pictures to remove"
    ),
    400: OpenApiTypes.OBJECT,
    409: OpenApiResponse(description="You are in a match or a tournament"),
}


class PrivacyView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = ProofSerializer

    def confirm(self):
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        confirm_identity(self.request.user, data.get("current_password"), data.get("otp"))

    def remove(self, action):
        self.confirm()
        try:
            leave_games(self.request.user)
        except StillPlaying:
            return Response(
                {"error": [gettext("Finish your match or tournament first.")]},
                status=status.HTTP_409_CONFLICT,
            )
        return Response({"pictures": action(self.request.user)})


class AccountPrivacyView(PrivacyView):
    @extend_schema(
        description='What the other requests ask for: "code" (2FA), "password" or nothing.',
        responses={200: OpenApiTypes.OBJECT},
        tags=["Privacy"],
    )
    def get(self, request):
        return Response({"username": request.user.username, "proof": get_proof(request.user)})


class ExportView(PrivacyView):
    @extend_schema(
        description="Everything the game keeps about you.",
        request=ProofSerializer,
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
        tags=["Privacy"],
    )
    def post(self, request):
        self.confirm()
        return Response(export_data(request.user))


class AnonymizeView(PrivacyView):
    @extend_schema(
        description=(
            "Replace your name, picture and profile with neutral ones, everywhere others see them. "
            "You keep your account, friends, messages and results."
        ),
        request=ProofSerializer,
        responses=REMOVED,
        tags=["Privacy"],
    )
    def post(self, request):
        return self.remove(anonymize)


class DeleteAccountView(PrivacyView):
    serializer_class = DeletionSerializer

    @extend_schema(
        description=(
            "Delete your account for good. Matches against other players stay in their history, "
            "without your name."
        ),
        request=DeletionSerializer,
        responses=REMOVED,
        tags=["Privacy"],
    )
    def post(self, request):
        return self.remove(delete_account)
