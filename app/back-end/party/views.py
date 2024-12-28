from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from dashboards.notify import push
from game.engine import registry

from . import lobby
from .invitations import forget_invitation


class DeclineView(APIView):
    """An invitation can be declined from any page, without a connection to the lobby."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description="Decline an invitation to a party.",
        request=None,
        responses={204: OpenApiResponse(description="Declined, or the party is gone")},
        tags=["Party"],
    )
    def post(self, request, party_id):
        registry.on_event_loop(lobby.decline, party_id, request.user.id)
        forget_invitation(request.user, party_id)
        push(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
