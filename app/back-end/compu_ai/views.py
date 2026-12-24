from django.shortcuts import render
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from .predictions import predict_scores
from .serializer import StatisticsSerializer
from rest_framework.response import Response
from rest_framework import status

# Create your views here.
class StatisticsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = StatisticsSerializer

    def get(self, request):
        user = request.user
        serializer = self.serializer_class(instance=user)
        return Response(serializer.data)


class PredictionsView(APIView):
    """Apart from the other statistics, because it takes much longer."""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = None

    def get(self, request):
        return Response({'future_predictions': predict_scores(request.user)})
