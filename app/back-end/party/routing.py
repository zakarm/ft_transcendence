from django.urls import path

from .consumers import PartyConsumer

websocket_urlpatterns = [path("ws/party/", PartyConsumer.as_asgi())]
